import os
import json
import streamlit as st
from dotenv import load_dotenv
import networkx as nx

# Import our indexing and QA logic
from indexer import build_index, INDEX_PATH
from qa_engine import get_qa_response, clear_qa_cache, load_document_cache

def get_graph_stats(documents):
    CONCEPTS = {
        "Evening Study": ["evening study", "session", "slot"],
        "Notifications": ["notification", "news post", "sms", "alert"],
        "Attendance": ["attendance", "absent", "roll call"],
        "Registration": ["register", "login", "database"],
        "Payments": ["payment", "fee", "cost"],
        "Calendar": ["calendar", "event", "schedule"],
        "Staff Setup": ["staff", "onboarding", "permission"]
    }
    
    G = nx.Graph()
    for concept in CONCEPTS:
        G.add_node(concept, type="concept")
        
    for doc in documents:
        filename = doc["filename"]
        G.add_node(filename, type="document")
        
        # Edges to concepts
        content_lower = doc["content"].lower()
        topic_lower = doc["topic"].lower()
        for concept, keywords in CONCEPTS.items():
            for keyword in keywords:
                if keyword in content_lower or keyword in topic_lower or keyword in filename.lower():
                    G.add_edge(filename, concept)
                    break

    # Edges between docs sharing same topic
    for i in range(len(documents)):
        for j in range(i + 1, len(documents)):
            doc1 = documents[i]
            doc2 = documents[j]
            if doc1["topic"] == doc2["topic"]:
                G.add_edge(doc1["filename"], doc2["filename"])

    # 1. Connected hub concept
    deg = dict(G.degree())
    concept_degrees = {c: deg.get(c, 0) for c in CONCEPTS}
    if concept_degrees:
        max_concept_deg = max(concept_degrees.values())
        hub_concepts = [c for c, d in concept_degrees.items() if d == max_concept_deg and d > 0]
        connected_hub = ", ".join(hub_concepts) if hub_concepts else "None"
    else:
        connected_hub = "None"

    # 2. Document(s) sharing the most concepts
    doc_concept_counts = {}
    for doc in documents:
        filename = doc["filename"]
        concept_count = 0
        content_lower = doc["content"].lower()
        topic_lower = doc["topic"].lower()
        for concept, keywords in CONCEPTS.items():
            for keyword in keywords:
                if keyword in content_lower or keyword in topic_lower or keyword in filename.lower():
                    concept_count += 1
                    break
        doc_concept_counts[filename] = concept_count
    
    if doc_concept_counts:
        max_concepts = max(doc_concept_counts.values())
        sharing_most_docs = [f.replace(".pdf", "") for f, c in doc_concept_counts.items() if c == max_concepts and c > 0]
        sharing_most = ", ".join(sharing_most_docs) if sharing_most_docs else "None"
    else:
        sharing_most = "None"

    # 3. Isolated documents
    isolated_docs = []
    for doc in documents:
        filename = doc["filename"]
        has_concept = False
        content_lower = doc["content"].lower()
        topic_lower = doc["topic"].lower()
        for concept, keywords in CONCEPTS.items():
            for keyword in keywords:
                if keyword in content_lower or keyword in topic_lower or keyword in filename.lower():
                    has_concept = True
                    break
            if has_concept:
                break
        if not has_concept:
            isolated_docs.append(filename.replace(".pdf", ""))
    isolated_text = ", ".join(isolated_docs) if isolated_docs else "None"

    # 4. Total concept nodes
    total_concepts = len(CONCEPTS)

    # 5. Total relationship edges
    total_edges = G.number_of_edges()

    return {
        "connected_hub": connected_hub,
        "sharing_most": sharing_most,
        "isolated_docs": isolated_text,
        "total_concepts": total_concepts,
        "total_edges": total_edges
    }

# Load environment variables
load_dotenv()

# Streamlit Page Settings
st.set_page_config(
    page_title="Knowledge Hub",
    page_icon="🧠",
    layout="wide",
)

# Premium Style Sheet Injection
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght=300;400;500;600;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', sans-serif;
    }
    
    .main-title {
        font-size: 2.8rem;
        font-weight: 800;
        background: linear-gradient(90deg, #6366F1, #3B82F6, #10B981);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.2rem;
    }
    
    .subtitle {
        color: #4B5563;
        font-size: 1.1rem;
        margin-bottom: 2rem;
        font-weight: 400;
    }
    
    .sidebar-title {
        font-size: 1.3rem;
        font-weight: 700;
        color: #1F2937;
        margin-bottom: 1rem;
    }
    
    .doc-card-active {
        background-color: #F0FDF4;
        border-left: 5px solid #10B981;
        padding: 12px;
        border-radius: 8px;
        margin-bottom: 12px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
        transition: all 0.2s ease-in-out;
    }
    
    .doc-card-active:hover {
        transform: translateY(-1px);
        box-shadow: 0 4px 6px rgba(0,0,0,0.05);
    }
    
    .doc-card-superseded {
        background-color: #FEF2F2;
        border-left: 5px solid #EF4444;
        padding: 12px;
        border-radius: 8px;
        margin-bottom: 12px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
        transition: all 0.2s ease-in-out;
        opacity: 0.9;
    }
    
    .doc-card-superseded:hover {
        transform: translateY(-1px);
        box-shadow: 0 4px 6px rgba(0,0,0,0.05);
        opacity: 1;
    }
    
    .badge-active {
        background-color: #10B981;
        color: white;
        padding: 3px 8px;
        border-radius: 12px;
        font-size: 0.7rem;
        font-weight: 700;
        display: inline-block;
        margin-top: 5px;
    }
    
    .badge-superseded {
        background-color: #EF4444;
        color: white;
        padding: 3px 8px;
        border-radius: 12px;
        font-size: 0.7rem;
        font-weight: 700;
        display: inline-block;
        margin-top: 5px;
    }
    
    .doc-meta {
        font-size: 0.8rem;
        color: #6B7280;
        margin: 2px 0;
    }
    
    .doc-name {
        font-size: 0.9rem;
        font-weight: 600;
        color: #1F2937;
    }
    
    .answer-container {
        background-color: #F9FAFB;
        border: 1px solid #E5E7EB;
        padding: 28px;
        border-radius: 12px;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.02), 0 2px 4px -1px rgba(0, 0, 0, 0.01);
        margin-top: 20px;
        line-height: 1.6;
    }
    
    .answer-header {
        font-size: 1.25rem;
        font-weight: 700;
        color: #111827;
        border-bottom: 2px solid #E5E7EB;
        padding-bottom: 8px;
        margin-bottom: 16px;
    }
    
    .source-header {
        font-size: 1rem;
        font-weight: 700;
        color: #374151;
        margin-top: 20px;
        margin-bottom: 8px;
    }
    
    .source-pill {
        background-color: #F3F4F6;
        border: 1px solid #D1D5DB;
        border-radius: 20px;
        padding: 4px 12px;
        margin-right: 8px;
        margin-bottom: 8px;
        display: inline-block;
        font-size: 0.8rem;
        color: #374151;
        font-weight: 500;
    }
    
    /* Style only secondary buttons (our quick start questions) */
    div.stButton > button[kind="secondary"] {
        background-color: #F8FAFC;
        color: #4F46E5;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        padding: 8px 16px;
        font-size: 0.85rem;
        font-weight: 500;
        text-align: left;
        transition: all 0.15s ease-in-out;
        width: 100%;
        margin-bottom: 4px;
        white-space: normal;
        word-wrap: break-word;
    }
    div.stButton > button[kind="secondary"]:hover {
        background-color: #EEF2F6;
        border-color: #6366F1;
        color: #312E81;
        transform: translateY(-1px);
    }
    
    [data-testid="stVerticalBlock"] {
        gap: 0.75rem !important;
    }
    
    div.stButton > button[kind="primary"] {
        margin-bottom: 0px !important;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state keys
if "qa_result" not in st.session_state:
    st.session_state["qa_result"] = None
if "last_query" not in st.session_state:
    st.session_state["last_query"] = ""
if "last_format" not in st.session_state:
    st.session_state["last_format"] = "Step by step"

# Auto-generate index if it's missing
if not os.path.exists(INDEX_PATH):
    with st.spinner("First-time setup: Indexing document guides..."):
        build_index()
        clear_qa_cache()

# Load indexed documents from memory cache
try:
    documents = load_document_cache()
except Exception as e:
    st.error(f"Error loading index: {e}")
    documents = []

# --- SIDEBAR CONFIGURATION ---
with st.sidebar:
    st.markdown('<div class="sidebar-title">⚙️ Control Panel</div>', unsafe_allow_html=True)
    
    st.markdown('<div class="sidebar-title" style="font-size: 1.1rem; margin-top: 1rem; margin-bottom: 0.2rem;">🤖 AI Model</div>', unsafe_allow_html=True)
    model_choice = st.selectbox(
        "Select Model:",
        ["Gemini (Built-in)", "NVIDIA Llama 3.3"],
        index=0,
        label_visibility="collapsed",
        key="model_choice_select"
    )
    
    nvidia_api_key = ""
    if model_choice == "NVIDIA Llama 3.3":
        existing_key = os.environ.get("NVIDIA_API_KEY", "")
        nvidia_api_key = st.text_input(
            "Enter NVIDIA API Key:",
            value=existing_key,
            type="password",
            key="nvidia_api_key_input"
        )
        if nvidia_api_key != existing_key:
            env_path = "d:\\TYCSE\\knowledge-base\\.env"
            lines = []
            key_found = False
            if os.path.exists(env_path):
                with open(env_path, "r", encoding="utf-8") as f:
                    lines = f.readlines()
            
            new_lines = []
            for line in lines:
                if line.strip().startswith("NVIDIA_API_KEY="):
                    new_lines.append(f"NVIDIA_API_KEY={nvidia_api_key}\n")
                    key_found = True
                else:
                    new_lines.append(line)
            if not key_found:
                new_lines.append(f"NVIDIA_API_KEY={nvidia_api_key}\n")
                
            with open(env_path, "w", encoding="utf-8") as f:
                f.writelines(new_lines)
            os.environ["NVIDIA_API_KEY"] = nvidia_api_key
            
    if model_choice == "Gemini (Built-in)":
        st.success("🟢 Connected to Antigravity Gemini Model")
        st.info("💡 No API key is required from the user.")
    elif nvidia_api_key.strip():
        st.success("🟢 NVIDIA Llama 3.3 API key stored.")

    # Calculate Knowledge Stats
    total_docs = len(documents)
    active_docs = sum(1 for d in documents if d["is_active"])
    superseded_docs = sum(1 for d in documents if not d["is_active"])
    
    # Identify topics with conflicts (topics with > 1 document)
    from collections import Counter
    topic_counts = Counter(d["topic"] for d in documents)
    conflict_topics = [topic for topic, count in topic_counts.items() if count > 1]
    conflict_text = ", ".join(conflict_topics) if conflict_topics else "None"
    
    # Calculate Graph Stats
    try:
        stats = get_graph_stats(documents)
    except Exception as e:
        stats = {
            "connected_hub": "Error",
            "sharing_most": "Error",
            "isolated_docs": "Error",
            "total_concepts": 0,
            "total_edges": 0
        }
        
    st.markdown("---")
    st.markdown("### 📊 Knowledge Base Stats")
    st.markdown(f"""
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; padding: 12px; border-radius: 8px; margin-bottom: 10px;">
        <div style="font-size: 0.85rem; color: #475569; margin-bottom: 6px;">Total Documents: <b style="color: #0F172A;">{total_docs}</b></div>
        <div style="font-size: 0.85rem; color: #475569; margin-bottom: 6px;">Active: <b style="color: #10B981;">{active_docs}</b></div>
        <div style="font-size: 0.85rem; color: #475569; margin-bottom: 10px;">Superseded: <b style="color: #EF4444;">{superseded_docs}</b></div>
        <div style="font-size: 0.82rem; color: #475569; border-top: 1px solid #E2E8F0; padding-top: 8px; line-height: 1.3;">
            <b>Version Conflicts:</b><br>
            <span style="color: #F59E0B; font-weight: 600;">{conflict_text}</span>
        </div>
    </div>
    <div style="background-color: #F0FDF4; border: 1px solid #DCFCE7; padding: 12px; border-radius: 8px; margin-bottom: 10px;">
        <div style="font-size: 0.88rem; font-weight: 700; color: #166534; margin-bottom: 8px; border-bottom: 1px solid #DCFCE7; padding-bottom: 4px;">Graph Metrics:</div>
        <div style="font-size: 0.82rem; color: #166534; margin-bottom: 6px;">Connected Hub Concept:<br><b style="color: #0F172A;">{stats['connected_hub']}</b></div>
        <div style="font-size: 0.82rem; color: #166534; margin-bottom: 6px;">Sharing Most Concepts:<br><b style="color: #0F172A;">{stats['sharing_most']}</b></div>
        <div style="font-size: 0.82rem; color: #166534; margin-bottom: 6px;">Isolated Documents:<br><b style="color: #0F172A;">{stats['isolated_docs']}</b></div>
        <div style="font-size: 0.82rem; color: #166534; margin-bottom: 6px;">Total Concept Nodes: <b style="color: #0F172A;">{stats['total_concepts']}</b></div>
        <div style="font-size: 0.82rem; color: #166534;">Total Relationship Edges: <b style="color: #0F172A;">{stats['total_edges']}</b></div>
    </div>
    """, unsafe_allow_html=True)

    # Rebuild Index Button
    st.markdown("---")
    st.markdown("### 🗂 Index Management")
    if st.button("🔄 Rebuild Knowledge Index", use_container_width=True):
        with st.spinner("Parsing PDFs and updating index..."):
            success = build_index()
            if success:
                clear_qa_cache()
                st.session_state["qa_result"] = None
                st.session_state["last_query"] = ""
                st.session_state["last_format"] = "Step by step"
                st.success("Index rebuilt successfully!")
                st.rerun()
            else:
                st.error("Failed to rebuild index. Check console logs.")

    # Show Loaded Documents
    st.markdown("---")
    st.markdown('<div class="sidebar-title">📚 Loaded Guides</div>', unsafe_allow_html=True)
    st.caption(f"Found {len(documents)} PDF documents in /docs")
    
    # Sort docs: active first, then by filename
    sorted_docs = sorted(documents, key=lambda d: (not d["is_active"], d["filename"]))
    
    for doc in sorted_docs:
        card_class = "doc-card-active" if doc["is_active"] else "doc-card-superseded"
        badge_class = "badge-active" if doc["is_active"] else "badge-superseded"
        badge_text = "Active" if doc["is_active"] else "Superseded"
        
        superseded_info = ""
        if not doc["is_active"] and doc["superseded_by"]:
            superseded_info = f'<div class="doc-meta" style="color: #DC2626;">Superseded by:<br><b>{doc["superseded_by"]}</b></div>'
            
        st.markdown(f"""
        <div class="{card_class}">
            <div class="doc-name">{doc['filename']}</div>
            <div class="doc-meta">Topic: <b>{doc['topic']}</b></div>
            <div class="doc-meta">Published: <b>{doc['publish_date']}</b></div>
            {superseded_info}
            <span class="{badge_class}">{badge_text}</span>
        </div>
        """, unsafe_allow_html=True)

# --- MAIN APP INTERFACE ---
st.markdown('<div class="main-title">🧠 Knowledge Hub</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">AI-Powered Knowledge Base for Unique Schools</div>', unsafe_allow_html=True)

# Main UI Tabs
tab_qa, tab_graph = st.tabs(["🔍 Q&A Assistant", "📊 Knowledge Graph"])

with tab_qa:
    # New Employee Quick Start Section
    st.markdown("### 🚀 New Employee Quick Start")
    st.caption("Click any of the common onboarding questions below to automatically search the support guides:")
    
    col_qs1, col_qs2 = st.columns([1, 1])
    
    quick_questions = [
        "How do I register and log in for the first time?",
        "How do I set up an evening study session from scratch?",
        "How do I add students to an evening study session?",
        "How do I mark attendance and notify parents of absent students?",
        "What is the difference between a Notification and a News post?"
    ]
    
    with col_qs1:
        for q in quick_questions[:3]:
            if st.button(f"❓ {q}", key=f"btn_{q.replace(' ', '_').replace('?', '')}"):
                st.session_state["query_input"] = q
                st.session_state["qa_result"] = None
                st.session_state["last_query"] = ""  # Force search execution on rerun
                st.session_state["trigger_search"] = True
                st.rerun()
                
    with col_qs2:
        for q in quick_questions[3:]:
            if st.button(f"❓ {q}", key=f"btn_{q.replace(' ', '_').replace('?', '')}"):
                st.session_state["query_input"] = q
                st.session_state["qa_result"] = None
                st.session_state["last_query"] = ""  # Force search execution on rerun
                st.session_state["trigger_search"] = True
                st.rerun()
                
    st.markdown("---")
    
    # Form setup
    st.markdown("### 🔍 Ask a Question")
    col1, col2 = st.columns([3, 1])
    
    with col1:
        question = st.text_input(
            "Enter your support query:",
            placeholder="e.g. How do I access evening study and create time slots?",
            key="query_input"
        )
        
        if question.strip():
            from qa_engine import detect_question_type
            detected_type = detect_question_type(question)
            st.markdown(
                f"<div style='margin-top: -12px; margin-bottom: 8px; font-size: 0.88rem; color: #4F46E5; font-weight: 600;'>"
                f"🔍 Detected Question Type: <span style='color: #1E1B4B;'>{detected_type}</span>"
                f"</div>",
                unsafe_allow_html=True
            )
            
    with col2:
        output_format = st.selectbox(
            "Output format:",
            ["Step by step", "Bullet points", "Plain paragraph"],
            key="format_selector"
        )
        
    # Search trigger
    search_clicked = st.button("🔍 Search Knowledge Base", type="primary", use_container_width=True)
    
    # Determine if search should be triggered (via button click, quick-start, or pressing Enter)
    enter_pressed = question.strip() != "" and question != st.session_state.get("last_query")
    trigger_search = search_clicked or st.session_state.get("trigger_search", False) or enter_pressed
    format_changed = (
        st.session_state.get("last_query", "").strip() != ""
        and question.strip() != ""
        and output_format != st.session_state.get("last_format")
    )
    
    if trigger_search or format_changed:
        if "trigger_search" in st.session_state:
            st.session_state["trigger_search"] = False
            
        if not question or question.strip() == "":
            st.error("Please enter a question first.")
        elif model_choice == "NVIDIA Llama 3.3" and not nvidia_api_key.strip():
            st.error("Please enter an NVIDIA API Key in the sidebar.")
        else:
            # Determine starting status label
            from qa_engine import detect_question_type
            q_type = detect_question_type(question)
            
            if q_type == "Full Scan":
                starting_label = "📋 Step 1 of 3 — Retrieving registration steps..."
            elif q_type == "Complex":
                starting_label = "📚 Analyzing documents..."
            else:
                starting_label = "🔍 Searching knowledge base..."
                
            with st.status(starting_label) as status:
                def update_status(label):
                    status.update(label=label)
                
                print(f"DEBUG: Question received = {question}")
                result = get_qa_response(
                    question, 
                    output_format, 
                    progress_callback=update_status,
                    model_choice=model_choice,
                    nvidia_api_key=nvidia_api_key
                )
                status.update(label="Complete!", state="complete")
                
            st.session_state["qa_result"] = result
            st.session_state["last_query"] = question
            st.session_state["last_format"] = output_format
            st.rerun()
            
    # Render cached result if available
    if st.session_state.get("qa_result") is not None:
        result = st.session_state["qa_result"]
        if st.session_state.get("last_query") == question:
            if isinstance(result, str):
                st.error(result)
            elif "Error" in result["answer"] and (result["answer"].startswith("Error:") or "Gemini" in result["answer"]):
                st.error(result["answer"])
            else:
                # Success
                with st.container(border=True):
                    st.markdown('<div class="answer-header">💡 AI Response</div>', unsafe_allow_html=True)
                    
                    model_used = result.get("model_used", "Gemini (Built-in)")
                    model_display = "Gemini" if model_used == "Gemini (Built-in)" else "NVIDIA Llama 3.3"
                    st.markdown(f"**🤖 Answered by: {model_display}**")
                    
                    # Render graph nodes attribution
                    graph_nodes_used = result.get("graph_nodes_used", "📊 Graph nodes used: None")
                    st.markdown(f"*{graph_nodes_used}*")
                    
                    st.markdown(result["answer"])
                    
                    # Check for sources
                    sources = result["sources"]
                    if sources:
                        st.markdown('<div class="source-header">📄 Sources Utilized:</div>', unsafe_allow_html=True)
                        pills_html = ""
                        for src in sources:
                            status_label = " (⚠️ Superseded)" if not src["is_active"] else ""
                            pills_html += f'<span class="source-pill"><b>{src["filename"]}</b> | Date: {src["publish_date"]}{status_label}</span> '
                        st.markdown(pills_html, unsafe_allow_html=True)
                        
                # If any of the used sources are superseded, show a dynamic alert box
                superseded_sources = [s for s in sources if not s["is_active"]]
                if superseded_sources:
                    st.warning(
                        "⚠️ **Notice:** This response includes information extracted from a superseded support document: "
                        f"({', '.join([s['filename'] for s in superseded_sources])}). "
                        "Please verify with the active version for the most up-to-date procedures."
                    )

with tab_graph:
    st.markdown("### 📊 Interactive Knowledge Graph")
    st.caption("Explore relationships between support documents and key system concepts. Nodes are color-coded (Green: Active Docs, Red: Superseded Docs, Indigo: Concepts) and sized by their connectivity.")
    
    # Read docs/knowledge_graph.html
    graph_path = os.path.join(os.path.dirname(INDEX_PATH), "docs", "knowledge_graph.html")
    if os.path.exists(graph_path):
        try:
            with open(graph_path, "r", encoding="utf-8") as f:
                graph_html = f.read()
            st.components.v1.html(graph_html, height=600)
        except Exception as e:
            st.error(f"Error loading knowledge graph visualization: {e}")
    else:
        st.warning("Knowledge graph visualization file not found. Rebuild the index to generate it.")
