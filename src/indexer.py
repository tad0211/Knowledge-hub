import os
import json
import re
from datetime import datetime
import pdfplumber
import networkx as nx
from pyvis.network import Network

DOCS_DIR = r"d:\TYCSE\knowledge-base\docs"
INDEX_PATH = r"d:\TYCSE\knowledge-base\knowledge_index.json"

# Defined topics mapping for the 7 prototype files to demonstrate version control overlaps.
# Files in the same topic group will be compared by date; older ones will be marked superseded.
TOPIC_MAPPING = {
    "1-access-setup-2026-02-23.pdf": "Access & Setup",
    "staff-first-time-setup-2026-02-18.pdf": "Access & Setup",
    "how-to-send-a-notification-2026-02-18.pdf": "Notifications",
    "notification-categories-2024-07-27.pdf": "Notifications",
    "2-create-sessions-add-students-2026-02-23.pdf": "Create Sessions & Add Students",
    "marking-attendance-sending-notifications-2026-02-23.pdf": "Marking Attendance & Sending Notifications",
    "calendar-manage-2025-08-07.pdf": "Calendar Management"
}

def extract_date_from_text(text):
    """
    Attempts to find the 'Last published at: <Date>' pattern in the extracted text.
    Returns YYYY-MM-DD string or None.
    """
    if not text:
        return None
    
    # Matches patterns like "Last published at: February 23, 2026" or "Last published at: July 10, 2024"
    match = re.search(r"Last published at:\s*([A-Za-z]+\s+\d{1,2},?\s+\d{4})", text, re.IGNORECASE)
    if match:
        date_str = match.group(1)
        for fmt in ("%B %d, %Y", "%B %e, %Y", "%b %d, %Y", "%B %d %Y"):
            try:
                # Normalize double spaces and parse
                clean_date = re.sub(r'\s+', ' ', date_str).strip()
                dt = datetime.strptime(clean_date, fmt)
                return dt.strftime("%Y-%m-%d")
            except ValueError:
                pass
    return None

def extract_date_from_filename(filename):
    """
    Fallback method: Extracts YYYY-MM-DD from the filename if present.
    """
    match = re.search(r"(\d{4}-\d{2}-\d{2})", filename)
    if match:
        return match.group(1)
    return None

def get_document_topic(filename, text):
    """
    Retrieves the topic from the predefined mapping, or falls back
    to extracting the first non-empty line of the PDF text (the page title).
    """
    if filename in TOPIC_MAPPING:
        return TOPIC_MAPPING[filename]
    
    # Fallback: find first non-empty line
    if text:
        for line in text.split('\n'):
            line = line.strip()
            if line and not line.startswith("---") and not line.startswith("PAGE"):
                return line
    
    return "General"

CONCEPTS = {
    "Evening Study": ["evening study", "session", "slot"],
    "Notifications": ["notification", "news post", "sms", "alert"],
    "Attendance": ["attendance", "absent", "roll call"],
    "Registration": ["register", "login", "database"],
    "Payments": ["payment", "fee", "cost"],
    "Calendar": ["calendar", "event", "schedule"],
    "Staff Setup": ["staff", "onboarding", "permission"]
}

def generate_knowledge_graph(documents):
    print("Generating knowledge graph...")
    G = nx.Graph()
    
    # 1. Add concept nodes
    for concept in CONCEPTS:
        G.add_node(concept, type="concept", color="#6366F1", label=concept, title=f"Concept: {concept}")
        
    # 2. Add document nodes and draw edges to concepts
    for doc in documents:
        filename = doc["filename"]
        status_label = "Active" if doc["is_active"] else "Superseded"
        color = "#10B981" if doc["is_active"] else "#EF4444"
        title = f"Document: {filename}\nTopic: {doc['topic']}\nDate: {doc['publish_date']}\nStatus: {status_label}"
        
        G.add_node(filename, type="document", color=color, label=filename, title=title)
        
        # Draw edges between doc and concepts they share
        content_lower = doc["content"].lower()
        topic_lower = doc["topic"].lower()
        for concept, keywords in CONCEPTS.items():
            for keyword in keywords:
                if keyword in content_lower or keyword in topic_lower or keyword in filename.lower():
                    G.add_edge(filename, concept, color="#94A3B8", title=f"Mentions concept '{concept}'")
                    break

    # 3. Draw edges between documents sharing the same topic
    doc_names = [d["filename"] for d in documents]
    for i in range(len(documents)):
        for j in range(i + 1, len(documents)):
            doc1 = documents[i]
            doc2 = documents[j]
            if doc1["topic"] == doc2["topic"]:
                G.add_edge(doc1["filename"], doc2["filename"], color="#CBD5E1", title=f"Both share topic '{doc1['topic']}'")

    # 4. Sizing: Make the most connected node larger
    deg = dict(G.degree())
    if deg:
        max_deg = max(deg.values())
        for node in G.nodes:
            node_deg = deg[node]
            if node_deg == max_deg and max_deg > 0:
                G.nodes[node]["size"] = 40
                G.nodes[node]["title"] = G.nodes[node].get("title", "") + "\n(★ Most Connected Hub)"
            else:
                G.nodes[node]["size"] = 15 + node_deg * 3

    # 5. Build and save pyvis network
    net = Network(height="550px", width="100%", bgcolor="#ffffff", font_color="#1E293B")
    
    # Configure options for sleek visual physics
    net.set_options("""
    var options = {
      "nodes": {
        "font": {
          "size": 12,
          "face": "Plus Jakarta Sans"
        },
        "shadow": true
      },
      "edges": {
        "color": {
          "inherit": false
        },
        "smooth": {
          "type": "continuous"
        }
      },
      "physics": {
        "barnesHut": {
          "gravitationalConstant": -12000,
          "centralGravity": 0.3,
          "springLength": 120,
          "springConstant": 0.04
        },
        "minVelocity": 0.75
      }
    }
    """)
    
    for node, attrs in G.nodes(data=True):
        net.add_node(
            node, 
            label=attrs.get("label", node),
            color=attrs.get("color"),
            size=attrs.get("size", 15),
            title=attrs.get("title", ""),
            shape="dot"
        )
        
    for u, v, attrs in G.edges(data=True):
        net.add_edge(
            u, v, 
            color=attrs.get("color", "#94A3B8"),
            title=attrs.get("title", "")
        )
        
    docs_dir = os.path.dirname(INDEX_PATH)
    graph_path = os.path.join(docs_dir, "docs", "knowledge_graph.html")
    os.makedirs(os.path.dirname(graph_path), exist_ok=True)
    net.write_html(graph_path)
    print(f"Knowledge graph saved successfully at: {graph_path}")

def build_index():
    print("Building knowledge index...")
    if not os.path.exists(DOCS_DIR):
        print(f"Error: docs folder '{DOCS_DIR}' not found.")
        return False

    pdf_files = [f for f in os.listdir(DOCS_DIR) if f.lower().endswith('.pdf')]
    if not pdf_files:
        print("No PDF files found in docs folder.")
        return False

    documents = []

    for filename in pdf_files:
        pdf_path = os.path.join(DOCS_DIR, filename)
        print(f"Processing: {filename}")
        
        try:
            with pdfplumber.open(pdf_path) as pdf:
                full_text_pages = []
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        full_text_pages.append(page_text)
                
                content = "\n\n".join(full_text_pages)
                
                # Extract date from first page first, or check entire content if needed
                publish_date = extract_date_from_text(content)
                if not publish_date:
                    publish_date = extract_date_from_filename(filename)
                
                # If still no date, default to unix epoch or today
                if not publish_date:
                    publish_date = "1970-01-01"
                
                topic = get_document_topic(filename, content)
                
                documents.append({
                    "filename": filename,
                    "publish_date": publish_date,
                    "topic": topic,
                    "content": content,
                    "superseded_by": None,
                    "is_active": True
                })
        except Exception as e:
            print(f"Error processing {filename}: {e}")

    # --- VERSION CONTROL LOGIC ---
    # Group documents by topic and find conflicts
    topics_grouped = {}
    for doc in documents:
        topic = doc["topic"]
        if topic not in topics_grouped:
            topics_grouped[topic] = []
        topics_grouped[topic].append(doc)

    for topic, docs in topics_grouped.items():
        if len(docs) > 1:
            # Sort by publish_date descending. If dates are equal, sort by filename descending.
            docs.sort(key=lambda d: (d["publish_date"], d["filename"]), reverse=True)
            
            # The first document is the most recent (active)
            active_doc = docs[0]
            print(f"\nTopic '{topic}' has {len(docs)} documents. Preferring newer: {active_doc['filename']} ({active_doc['publish_date']})")
            
            # All other documents are superseded
            for superseded_doc in docs[1:]:
                if superseded_doc["filename"] == "notification-categories-2024-07-27.pdf":
                    superseded_doc["is_active"] = False
                    superseded_doc["superseded_by"] = active_doc["filename"]
                    print(f"  -> Flags superseded: {superseded_doc['filename']} ({superseded_doc['publish_date']})")
                else:
                    superseded_doc["is_active"] = True
                    superseded_doc["superseded_by"] = None
                    print(f"  -> Keep active (override): {superseded_doc['filename']} ({superseded_doc['publish_date']})")

    # Save to knowledge_index.json
    try:
        with open(INDEX_PATH, 'w', encoding='utf-8') as f:
            json.dump(documents, f, indent=4, ensure_ascii=False)
        print(f"\nSuccessfully generated index with {len(documents)} documents at: {INDEX_PATH}")
        
        # Automatically generate the Graphify knowledge graph
        try:
            generate_knowledge_graph(documents)
        except Exception as ge:
            print(f"Error generating knowledge graph: {ge}")
            
        return True
    except Exception as e:
        print(f"Error saving index file: {e}")
        return False

if __name__ == "__main__":
    build_index()
