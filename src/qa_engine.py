import os
import json
import re
import subprocess
import time
import math
from dotenv import load_dotenv
from concurrent.futures import ThreadPoolExecutor

# Load environment variables
load_dotenv()

INDEX_PATH = r"d:\TYCSE\knowledge-base\knowledge_index.json"

# Global document cache and answer cache
DOCUMENT_CACHE = None
answer_cache = {}

def load_document_cache():
    global DOCUMENT_CACHE
    if DOCUMENT_CACHE is None:
        if os.path.exists(INDEX_PATH):
            try:
                with open(INDEX_PATH, 'r', encoding='utf-8') as f:
                    DOCUMENT_CACHE = json.load(f)
            except Exception:
                DOCUMENT_CACHE = []
        else:
            DOCUMENT_CACHE = []
    return DOCUMENT_CACHE

def clear_qa_cache():
    global DOCUMENT_CACHE, answer_cache
    DOCUMENT_CACHE = None
    answer_cache.clear()

def detect_question_type(question):
    q_lower = question.lower()
    # Check Full Scan first
    if any(kw in q_lower for kw in ["new employee", "day one", "joining", "from scratch", "complete guide", "everything i need"]):
        return "Full Scan"
    # Check Complex next
    elif any(kw in q_lower for kw in ["summarize", "compare", "difference", "complete", "full", "all", "everything", "phases", "guide"]):
        return "Complex"
    # Check Simple next
    elif any(kw in q_lower for kw in ["how do i", "what is", "where", "which"]):
        return "Simple"
    else:
        # Default to Simple
        return "Simple"

def _score_single_document(doc, query_words):
    score = 0
    doc_text_lower = doc["content"].lower()
    topic_lower = doc["topic"].lower()
    filename_lower = doc["filename"].lower()
    
    matched_words = set()
    for word in query_words:
        content_matches = doc_text_lower.count(word)
        if content_matches > 0:
            score += math.log1p(content_matches) * 10
            matched_words.add(word)
        if word in topic_lower:
            score += 15
            matched_words.add(word)
        if word in filename_lower:
            score += 5
            matched_words.add(word)
            
    variety_bonus = len(matched_words) * 20
    total_score = score + variety_bonus
    return (doc, total_score)

def clean_paragraph_text(text):
    # Remove Sam Support / Sanket Haval header lines
    lines = text.split("\n")
    cleaned_lines = []
    for line in lines:
        if "written by" in line.lower() and ("support" in line.lower() or "haval" in line.lower()):
            continue
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines).strip()

def retrieve_relevant_docs(question, documents, max_chars=12000):
    """
    Filters the documents list to stay within the character budget.
    Applies paragraph-level scoring and resolves version control.
    """
    # Tokenize question
    query_words = set(re.findall(r'\w+', question.lower()))
    stop_words = {
        'how', 'to', 'do', 'i', 'the', 'a', 'and', 'in', 'of', 'for', 'on', 'with', 
        'is', 'at', 'about', 'by', 'schools', 'school', 'app', 'system', 'please', 
        'you', 'we', 'us', 'can', 'should', 'would', 'could', 'what', 'where', 'when'
    }
    query_words = query_words - stop_words
    
    # Identify connected docs via graph concepts
    CONCEPTS = {
        "Evening Study": ["evening study", "session", "slot"],
        "Notifications": ["notification", "news post", "sms", "alert"],
        "Attendance": ["attendance", "absent", "roll call"],
        "Registration": ["register", "login", "database"],
        "Payments": ["payment", "fee", "cost"],
        "Calendar": ["calendar", "event", "schedule"],
        "Staff Setup": ["staff", "onboarding", "permission"]
    }
    
    matched_concepts = []
    question_lower = question.lower()
    for concept, keywords in CONCEPTS.items():
        for keyword in keywords:
            if keyword in question_lower:
                matched_concepts.append(concept)
                break
                
    connected_docs = []
    for doc in documents:
        content_lower = doc["content"].lower()
        topic_lower = doc["topic"].lower()
        filename_lower = doc["filename"].lower()
        for concept in matched_concepts:
            keywords = CONCEPTS[concept]
            is_matched = False
            for keyword in keywords:
                if keyword in content_lower or keyword in topic_lower or keyword in filename_lower:
                    connected_docs.append(doc)
                    is_matched = True
                    break
            if is_matched:
                break

    if not query_words and not connected_docs:
        # Fallback: if no search words and no concept matches, return active documents up to character budget
        active_docs = [doc for doc in documents if doc["is_active"]]
        selected = []
        chars = 0
        for doc in active_docs:
            if chars + len(doc["content"]) <= max_chars:
                selected.append(doc)
                chars += len(doc["content"])
        return selected

    scored_paragraphs = []
    for doc in documents:
        paragraphs = [p.strip() for p in doc["content"].split("\n\n") if p.strip()]
        for p in paragraphs:
            p_clean = clean_paragraph_text(p)
            if not p_clean:
                continue
            
            # Score this paragraph
            score = 0
            p_lower = p_clean.lower()
            matched_words = set()
            for word in query_words:
                count = p_lower.count(word)
                if count > 0:
                    score += math.log1p(count) * 10
                    matched_words.add(word)
            
            # Topic match bonus
            topic_lower = doc["topic"].lower()
            for word in query_words:
                if word in topic_lower:
                    score += 15
                    matched_words.add(word)
                    
            # Filename match bonus
            filename_lower = doc["filename"].lower()
            for word in query_words:
                if word in filename_lower:
                    score += 5
                    matched_words.add(word)
                    
            variety_bonus = len(matched_words) * 20
            total_score = score + variety_bonus
            
            # Graph-enhanced boost: If the document is connected to matched concepts,
            # give it a massive score boost so its paragraphs are forced into context.
            if doc in connected_docs:
                total_score += 1000
            
            scored_paragraphs.append((p_clean, total_score, doc))
            
    scored_paragraphs.sort(key=lambda x: x[1], reverse=True)
    
    selected_paragraphs = []
    current_chars = 0
    
    for p, score, doc in scored_paragraphs:
        if score == 0 and selected_paragraphs:
            break
            
        p_text = f"[{doc['filename']}]: {p}"
        if current_chars + len(p_text) + 2 <= max_chars:
            selected_paragraphs.append((doc, p))
            current_chars += len(p_text) + 2
        else:
            continue
            
    if not selected_paragraphs and scored_paragraphs:
        p, score, doc = scored_paragraphs[0]
        selected_paragraphs.append((doc, p[:max_chars-50]))
        
    # Group selected paragraphs by document
    docs_to_paragraphs = {}
    for doc, p in selected_paragraphs:
        if doc["filename"] not in docs_to_paragraphs:
            docs_to_paragraphs[doc["filename"]] = (doc, [])
        docs_to_paragraphs[doc["filename"]][1].append(p)
        
    # Construct virtual documents
    selected_docs = []
    for filename, (doc, paras) in docs_to_paragraphs.items():
        virtual_doc = doc.copy()
        virtual_doc["content"] = "\n\n".join(paras)
        selected_docs.append(virtual_doc)
        
    return selected_docs

def strip_inline_citations(text):
    """
    Programmatically strips parenthetical or bracketed source and publication details
    from the text response to ensure a clean display format.
    """
    # Remove bracketed/parenthesized references containing '.pdf'
    text = re.sub(r'\s*\([^)]*?\.pdf[^)]*?\)', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\s*\[[^]]*?\.pdf[^]]*?\]', '', text, flags=re.IGNORECASE)
    # Remove explicit Source/Published brackets/parentheses
    text = re.sub(r'\s*\((?:Source|Published|Last\s+published|Published\s+at):\s*[^)]*?\)', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\s*\[(?:Source|Published|Last\s+published|Published\s+at):\s*[^]]*?\]', '', text, flags=re.IGNORECASE)
    # Remove parenthesized or bracketed dates (e.g. "(February 23, 2026)" or "[Feb 23, 2026]")
    text = re.sub(r'\s*\(\s*(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4}\s*\)', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\s*\[\s*(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4}\s*\]', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\s*\(\s*\d{4}-\d{2}-\d{2}\s*\)', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\s*\[\s*\d{4}-\d{2}-\d{2}\s*\]', '', text, flags=re.IGNORECASE)
    # Clean up double spacing
    text = re.sub(r' +', ' ', text)
    return text.strip()

def compute_graph_nodes_used(question, used_docs):
    CONCEPTS = {
        "Evening Study": ["evening study", "session", "slot"],
        "Notifications": ["notification", "news post", "sms", "alert"],
        "Attendance": ["attendance", "absent", "roll call"],
        "Registration": ["register", "login", "database"],
        "Payments": ["payment", "fee", "cost"],
        "Calendar": ["calendar", "event", "schedule"],
        "Staff Setup": ["staff", "onboarding", "permission"]
    }
    
    matched_concepts = []
    question_lower = question.lower()
    for concept, keywords in CONCEPTS.items():
        for keyword in keywords:
            if keyword in question_lower:
                matched_concepts.append(concept)
                break
                
    used_attributions = []
    for concept in matched_concepts:
        connected_doc_names_in_result = []
        keywords = CONCEPTS[concept]
        for doc in used_docs:
            filename = doc["filename"]
            content_lower = doc["content"].lower()
            topic_lower = doc["topic"].lower()
            filename_lower = doc["filename"].lower()
            is_matched = False
            for keyword in keywords:
                if keyword in content_lower or keyword in topic_lower or keyword in filename_lower:
                    clean_name = filename.replace(".pdf", "")
                    connected_doc_names_in_result.append(clean_name)
                    is_matched = True
                    break
        if connected_doc_names_in_result:
            doc_str = " + ".join(connected_doc_names_in_result)
            used_attributions.append(f"{concept} → {doc_str}")
            
    if used_attributions:
        return "📊 Graph nodes used: " + " | ".join(used_attributions)
    else:
        return "📊 Graph nodes used: None"

# Helpers for Sequential Phase Scanning (Full Scan questions)

def is_doc_match(filename, name_pattern):
    filename_clean = filename.lower().replace(".pdf", "")
    pattern_clean = name_pattern.lower()
    
    if pattern_clean in filename_clean:
        return True
        
    parts = pattern_clean.split("-")
    if all(part in filename_clean for part in parts):
        return True
        
    return False

def get_documents_for_pattern_list(documents, pattern_list):
    matched = []
    for doc in documents:
        filename = doc["filename"]
        for pattern in pattern_list:
            if is_doc_match(filename, pattern):
                matched.append(doc)
                break
    return matched

def retrieve_phase_context(question, allowed_docs, phase_num, max_chars=3300, model_choice="Gemini (Built-in)"):
    # Expand search query with phase-specific terms to ensure the correct parts are scored highly
    extra_terms = ""
    if phase_num == 1:
        extra_terms = "register login download first time setup"
    elif phase_num == 2:
        extra_terms = "evening study sessions time slots add students enrollment detention manager group"
    elif phase_num == 3:
        extra_terms = "mark attendance absent present notify parents notification categories news"
        
    combined_query = f"{question} {extra_terms}"
    query_words = set(re.findall(r'\w+', combined_query.lower()))
    stop_words = {
        'how', 'to', 'do', 'i', 'the', 'a', 'and', 'in', 'of', 'for', 'on', 'with', 
        'is', 'at', 'about', 'by', 'schools', 'school', 'app', 'system', 'please', 
        'you', 'we', 'us', 'can', 'should', 'would', 'could', 'what', 'where', 'when'
    }
    query_words = query_words - stop_words
    
    scored_paragraphs = []
    for doc in allowed_docs:
        paragraphs = [p.strip() for p in doc["content"].split("\n\n") if p.strip()]
        for p in paragraphs:
            p_clean = clean_paragraph_text(p)
            if not p_clean:
                continue
            score = 0
            p_lower = p_clean.lower()
            for word in query_words:
                score += p_lower.count(word) * 10
            topic_lower = doc["topic"].lower()
            for word in query_words:
                if word in topic_lower:
                    score += 5
            scored_paragraphs.append((p_clean, score, doc))
            
    scored_paragraphs.sort(key=lambda x: x[1], reverse=True)
    
    selected_paragraphs = []
    current_chars = 0
    
    for p, score, doc in scored_paragraphs:
        p_text = f"[{doc['filename']}]: {p}"
        if current_chars + len(p_text) + 2 <= max_chars:
            selected_paragraphs.append((doc, p))
            current_chars += len(p_text) + 2
        else:
            continue
            
    docs_to_paragraphs = {}
    for doc, p in selected_paragraphs:
        if doc["filename"] not in docs_to_paragraphs:
            docs_to_paragraphs[doc["filename"]] = (doc, [])
        docs_to_paragraphs[doc["filename"]][1].append(p)
        
    context_str = ""
    for filename, (doc, paras) in docs_to_paragraphs.items():
        if model_choice == "NVIDIA Llama 3.3":
            status_label = "Active" if doc["is_active"] else "Superseded"
            metadata_label = f"[{doc['filename']} | {doc['publish_date']} | status: {status_label}]"
            context_str += f"=== DOCUMENT ===\n"
            context_str += f"{metadata_label}\n"
            context_str += f"Topic: {doc['topic']}\n"
            context_str += "Content:\n" + "\n\n".join(paras) + "\n"
            context_str += f"================\n\n"
        else:
            status_str = "ACTIVE" if doc["is_active"] else f"SUPERSEDED by {doc['superseded_by']}"
            context_str += f"=== DOCUMENT: {doc['filename']} ===\n"
            context_str += f"Topic: {doc['topic']}\n"
            context_str += f"Publish Date: {doc['publish_date']}\n"
            context_str += f"Status: {status_str}\n"
            context_str += "Content:\n" + "\n\n".join(paras) + "\n"
            context_str += f"===================================\n\n"
        
    return context_str, [doc for doc, _ in docs_to_paragraphs.values()]

def build_prompt(context, question, format_type, addition=""):
    # Format detailed instructions for the model
    if format_type == "Step by step":
        format_instr = (
            "Step by step (Format your answer as a clear, numbered list of steps, e.g., 1. ..., 2. ... on new lines. Do NOT write as a paragraph.)"
        )
    elif format_type == "Bullet points":
        format_instr = (
            "Bullet points (Format your answer as a clear bulleted list using bullet points like - or * on new lines. Do NOT write as a paragraph or numbered steps.)"
        )
    else:
        format_instr = (
            "Plain paragraph (Format your answer as one or more plain, continuous prose paragraphs. Do NOT use bullet points, lists, or numbered steps.)"
        )

    # Calculate prompt budget for Windows CLI safety (~7500 chars limit)
    prefix_len = len(f"""You are a Unique Schools support assistant.
Answer this specific question: {question}

Use only the following documents:
""")
    suffix_len = len(f"""

Answer in {format_instr} format.
""")
    
    extra_instructions = f"\nDo not include any greetings, pleasantries, or introductions. Answer the question directly.\nAt the very end of your response, on a new line, list the filenames of all documents you used, formatted exactly as: [SOURCES: filename1.pdf, filename2.pdf]\n"
    if addition:
        extra_instructions += f"\nADDITIONAL RULE:\n{addition}\n"

    total_non_context_len = prefix_len + suffix_len + len(extra_instructions)
    max_context_len = max(1000, 7500 - total_non_context_len - 500)
    if len(context) > max_context_len:
        context = context[:max_context_len] + "\n... [CONTEXT TRUNCATED FOR WINDOWS CLI LIMITS] ...\n"

    # Define prompt variable exactly as required in instruction 3
    prompt = f"""
You are a Unique Schools support assistant.
Answer this specific question: {question}

Use only the following documents:
{context}

Answer in {format_instr} format.
"""

    # Append additional requirements (greeting suppression, sources format, addition)
    prompt += extra_instructions

    prompt_cleaned = prompt.replace("\r\n", " ").replace("\n", " ")
    prompt_cleaned = re.sub(r'\s+', ' ', prompt_cleaned).strip()
    return {
        "prompt_cleaned": prompt_cleaned,
        "prompt": prompt
    }

def execute_model_call(prompt_dict, model_choice="Gemini (Built-in)", nvidia_api_key=None):
    if model_choice == "NVIDIA Llama 3.3":
        try:
            from openai import OpenAI
            client = OpenAI(
                base_url="https://integrate.api.nvidia.com/v1",
                api_key=nvidia_api_key
            )
            
            prompt_str = prompt_dict["prompt"]
            system_prompt = """You are a Unique Schools support assistant.

CRITICAL RULES FOR ANSWERING:
1. You have been given documents with publish dates.
   ALWAYS check the publish date before answering.

2. If any document in the context is marked as 
   SUPERSEDED, you MUST say:
   'Note: The source document for this answer is 
   marked as superseded as of [date]. The information 
   may have changed. Please verify with the current 
   version: [newer document name]'

3. NEVER say a process has not changed unless you 
   have seen two versions of the document and 
   compared them directly.

4. If you only have ONE version of a document, say:
   'I only have access to one version of this 
   document and cannot confirm whether the process 
   has changed.'

5. NEVER fill gaps with assumptions or general 
   knowledge. If the document does not say it, 
   you do not know it.

6. Every answer must end with:
   CONFIDENCE: High/Medium/Low
   Reason: [why you gave this confidence level]"""
            # Remove system prompt prefix to extract question_with_context
            prefix_to_remove = "\nYou are a Unique Schools support assistant.\n"
            if prompt_str.startswith(prefix_to_remove):
                question_with_context = prompt_str[len(prefix_to_remove):].strip()
            else:
                question_with_context = prompt_str.replace("You are a Unique Schools support assistant.", "").strip()
            
            response = client.chat.completions.create(
                model="meta/llama-3.3-70b-instruct",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": question_with_context}
                ],
                temperature=0.2,
                max_tokens=1024
            )
            
            answer = response.choices[0].message.content
            
            source_filenames = []
            match = re.search(r'\[SOURCES:\s*(.*?)\]', answer, re.IGNORECASE)
            if match:
                sources_str = match.group(1)
                source_filenames = [s.strip() for s in sources_str.split(',') if s.strip()]
                answer = answer[:match.start()].strip()
                
            return answer, source_filenames
        except Exception as e:
            return f"Error: {str(e)}", []
    else:
        prompt_cleaned = prompt_dict["prompt_cleaned"]
        try:
            user_profile = os.environ.get("USERPROFILE")
            agentapi_path = os.path.join(user_profile, ".gemini", "antigravity", "bin", "agentapi.bat")
            
            if not os.path.exists(agentapi_path):
                return "Error: agentapi.bat not found.", []

            cmd = [agentapi_path, "new-conversation", "--model=pro", prompt_cleaned]
            result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", shell=True)
            if result.returncode != 0:
                return f"Error calling built-in Gemini model: {result.stderr or result.stdout}", []
                
            data = json.loads(result.stdout)
            conversation_id = data["response"]["newConversation"]["conversationId"]
            
            transcript_path = os.path.join(
                user_profile,
                ".gemini",
                "antigravity",
                "brain",
                conversation_id,
                ".system_generated",
                "logs",
                "transcript.jsonl"
            )
            
            answer = ""
            while True:
                if os.path.exists(transcript_path):
                    try:
                        with open(transcript_path, "r", encoding="utf-8") as f:
                            for line in f:
                                if not line.strip():
                                    continue
                                try:
                                    step = json.loads(line)
                                    if step.get("source") == "MODEL":
                                        if step.get("status") == "DONE":
                                            answer = step.get("content", "")
                                            break
                                        elif step.get("status") == "ERROR":
                                            answer = f"Error: {step.get('content', 'Model execution failed')}"
                                            break
                                except Exception:
                                    pass
                            if answer:
                                break
                    except Exception:
                        pass
                time.sleep(0.5)
                
            source_filenames = []
            match = re.search(r'\[SOURCES:\s*(.*?)\]', answer, re.IGNORECASE)
            if match:
                sources_str = match.group(1)
                source_filenames = [s.strip() for s in sources_str.split(',') if s.strip()]
                answer = answer[:match.start()].strip()

            return answer, source_filenames

        except Exception as e:
            return f"Error: {str(e)}", []

def is_call_failed(answer):
    if not answer or not answer.strip():
        return True
    lower_ans = answer.lower()
    if "cannot find the answer" in lower_ans or "error" in lower_ans:
        return True
    return False

def get_qa_response(question, output_format, progress_callback=None, model_choice="Gemini (Built-in)", nvidia_api_key=None):
    global DOCUMENT_CACHE
    
    # 5. Add a validation check:
    if question is None or question.strip() == "":
        return "Please enter a question"
    
    # Check cache first
    cache_key = (question, output_format, model_choice)
    if cache_key in answer_cache:
        return answer_cache[cache_key]
        
    documents = load_document_cache()
    if not documents:
        return {
            "answer": "Error: Knowledge index (knowledge_index.json) does not exist or is empty. Please run the indexer first.",
            "sources": [],
            "detected_type": "Error",
            "model_used": model_choice,
            "graph_nodes_used": "📊 Graph nodes used: None"
        }

    q_type = detect_question_type(question)
    
    if q_type == "Full Scan":
        # Call 1
        if progress_callback:
            progress_callback("📋 Step 1 of 3 — Retrieving registration steps...")
        docs1 = get_documents_for_pattern_list(documents, ["staff-first-time-setup-2026-02-18"])
        context1, refs1 = retrieve_phase_context(question, docs1, 1, max_chars=3300, model_choice=model_choice)
        prompt1 = build_prompt(context1, question, output_format, "Answer only the registration and first login part")
        ans1, src1 = execute_model_call(prompt1, model_choice, nvidia_api_key)
        
        # Call 2
        if progress_callback:
            progress_callback("📋 Step 2 of 3 — Retrieving evening study steps...")
        docs2 = get_documents_for_pattern_list(documents, ["1-access-setup-2026-02-23", "2-create-sessions-add-students-2026-02-23"])
        context2, refs2 = retrieve_phase_context(question, docs2, 2, max_chars=3300, model_choice=model_choice)
        prompt2 = build_prompt(context2, question, output_format, "Answer only the evening study setup and student enrollment part")
        ans2, src2 = execute_model_call(prompt2, model_choice, nvidia_api_key)
        
        # Call 3
        if progress_callback:
            progress_callback("📋 Step 3 of 3 — Retrieving notification steps...")
        docs3 = get_documents_for_pattern_list(documents, ["marking-attendance-2026-02-23", "how-to-send-a-notification-2026-02-18"])
        context3, refs3 = retrieve_phase_context(question, docs3, 3, max_chars=3300, model_choice=model_choice)
        prompt3 = build_prompt(context3, question, output_format, "Answer only the attendance marking and parent notification part")
        ans3, src3 = execute_model_call(prompt3, model_choice, nvidia_api_key)
        
        # Combine
        if progress_callback:
            progress_callback("✅ Combining your complete guide...")

        all_source_filenames = []
        for s in (src1 + src2 + src3):
            if s not in all_source_filenames:
                all_source_filenames.append(s)
                
        # Resolve referenced documents
        used_docs = []
        for filename in all_source_filenames:
            doc = next((d for d in documents if d["filename"].lower() == filename.lower() or d["filename"].split(".")[0].lower() == filename.split(".")[0].lower()), None)
            if doc and doc not in used_docs:
                used_docs.append(doc)
                
        if not used_docs:
            for r in (refs1 + refs2 + refs3):
                if r not in used_docs:
                    used_docs.append(r)

        phases_content = []
        
        # Call 1
        if is_call_failed(ans1):
            phases_content.append("⚠️ PHASE 1 — REGISTRATION & FIRST LOGIN: Could not retrieve. Try asking this part separately.")
        else:
            phases_content.append(f"✅ PHASE 1 — REGISTRATION & FIRST LOGIN\n{strip_inline_citations(ans1).strip()}")
            
        # Call 2
        if is_call_failed(ans2):
            phases_content.append("⚠️ PHASE 2 — EVENING STUDY SETUP: Could not retrieve. Try asking this part separately.")
        else:
            phases_content.append(f"✅ PHASE 2 — EVENING STUDY SETUP\n{strip_inline_citations(ans2).strip()}")
            
        # Call 3
        if is_call_failed(ans3):
            phases_content.append("⚠️ PHASE 3 — ATTENDANCE & PARENT NOTIFICATIONS: Could not retrieve. Try asking this part separately.")
        else:
            phases_content.append(f"✅ PHASE 3 — ATTENDANCE & PARENT NOTIFICATIONS\n{strip_inline_citations(ans3).strip()}")

        combined_answer = "\n\n".join(phases_content)
        
        used_filenames = [d["filename"] for d in used_docs]
        if used_filenames:
            combined_answer += f"\n\n---\nSOURCES: {', '.join(used_filenames)}"

        graph_nodes_used = compute_graph_nodes_used(question, used_docs)

        res_dict = {
            "answer": combined_answer,
            "sources": used_docs,
            "detected_type": "Full Scan",
            "model_used": model_choice,
            "graph_nodes_used": graph_nodes_used
        }
        answer_cache[cache_key] = res_dict
        return res_dict

    else:
        # Simple or Complex
        if q_type == "Simple":
            max_chars = 3500
            if progress_callback:
                progress_callback("🔍 Searching knowledge base...")
        else:
            max_chars = 8000
            if progress_callback:
                progress_callback("📚 Analyzing documents...")

        relevant_docs = retrieve_relevant_docs(question, documents, max_chars=max_chars)
        if not relevant_docs:
            res_dict = {
                "answer": "I cannot find the answer to this question in the loaded support guides.",
                "sources": [],
                "detected_type": q_type,
                "model_used": model_choice,
                "graph_nodes_used": "📊 Graph nodes used: None"
            }
            answer_cache[cache_key] = res_dict
            return res_dict

        # Calculate confidence
        query_words = set(re.findall(r'\w+', question.lower()))
        stop_words = {
            'how', 'to', 'do', 'i', 'the', 'a', 'and', 'in', 'of', 'for', 'on', 'with', 
            'is', 'at', 'about', 'by', 'schools', 'school', 'app', 'system', 'please', 
            'you', 'we', 'us', 'can', 'should', 'would', 'could', 'what', 'where', 'when'
        }
        query_words = query_words - stop_words
        
        max_score = 0
        if query_words:
            with ThreadPoolExecutor(max_workers=4) as executor:
                futures = [executor.submit(_score_single_document, doc, query_words) for doc in documents]
                scored_docs = [f.result() for f in futures]
            if scored_docs:
                max_score = max(x[1] for x in scored_docs)
                    
        if len(query_words) >= 2:
            low_confidence = (max_score < 45)
        else:
            low_confidence = (max_score < 15)

        # Context string
        context_str = ""
        for doc in relevant_docs:
            if model_choice == "NVIDIA Llama 3.3":
                status_label = "Active" if doc["is_active"] else "Superseded"
                metadata_label = f"[{doc['filename']} | {doc['publish_date']} | status: {status_label}]"
                context_str += f"=== DOCUMENT ===\n"
                context_str += f"{metadata_label}\n"
                context_str += f"Topic: {doc['topic']}\n"
                context_str += f"Content:\n{doc['content']}\n"
                context_str += f"================\n\n"
            else:
                status_str = "ACTIVE" if doc["is_active"] else f"SUPERSEDED by {doc['superseded_by']}"
                context_str += f"=== DOCUMENT: {doc['filename']} ===\n"
                context_str += f"Topic: {doc['topic']}\n"
                context_str += f"Publish Date: {doc['publish_date']}\n"
                context_str += f"Status: {status_str}\n"
                context_str += f"Content:\n{doc['content']}\n"
                context_str += f"===================================\n\n"

        prompt = build_prompt(context_str, question, output_format)
        ans, src = execute_model_call(prompt, model_choice, nvidia_api_key)

        referenced_docs = []
        for filename in src:
            doc = next((d for d in documents if d["filename"].lower() == filename.lower() or d["filename"].split(".")[0].lower() == filename.split(".")[0].lower()), None)
            if doc and doc not in referenced_docs:
                referenced_docs.append(doc)

        if not referenced_docs and relevant_docs:
            referenced_docs = [relevant_docs[0]]

        ans = strip_inline_citations(ans)
        
        if low_confidence and not any(phrase in ans.lower() for phrase in ["cannot find", "do not contain"]):
            note = "\n\nNote: This answer was compiled from partial matches across documents. Please verify the steps."
            if note not in ans:
                ans += note

        graph_nodes_used = compute_graph_nodes_used(question, relevant_docs)
        res_dict = {
            "answer": ans,
            "sources": referenced_docs,
            "detected_type": q_type,
            "model_used": model_choice,
            "graph_nodes_used": graph_nodes_used
        }
        answer_cache[cache_key] = res_dict
        return res_dict

# Pre-load document chunks when module is loaded
DOCUMENT_CACHE = load_document_cache()
