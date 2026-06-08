import os
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

PDF_PATH = r"d:\TYCSE\knowledge-base\project_documentation.pdf"

def generate_pdf():
    doc = SimpleDocTemplate(
        PDF_PATH,
        pagesize=letter,
        rightMargin=54,
        leftMargin=54,
        topMargin=54,
        bottomMargin=54
    )
    
    styles = getSampleStyleSheet()
    
    # Custom Palette
    primary_color = colors.HexColor('#4F46E5')  # Indigo
    secondary_color = colors.HexColor('#0EA5E9')  # Sky Blue
    text_color = colors.HexColor('#1E293B')  # Dark Slate
    body_text_color = colors.HexColor('#334155')  # Slate Grey
    
    # Custom Styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=24,
        leading=28,
        textColor=primary_color,
        spaceAfter=5
    )
    
    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=16,
        textColor=secondary_color,
        spaceAfter=15
    )
    
    h1_style = ParagraphStyle(
        'DocH1',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=text_color,
        spaceBefore=14,
        spaceAfter=8,
        keepWithNext=True
    )
    
    body_style = ParagraphStyle(
        'DocBody',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=body_text_color,
        spaceAfter=6
    )
    
    bold_body_style = ParagraphStyle(
        'DocBoldBody',
        parent=body_style,
        fontName='Helvetica-Bold'
    )
    
    bullet_style = ParagraphStyle(
        'DocBullet',
        parent=body_style,
        leftIndent=15,
        firstLineIndent=-10,
        spaceAfter=4
    )
    
    code_style = ParagraphStyle(
        'DocCode',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=9,
        leading=12,
        textColor=colors.HexColor('#0F172A'),
        spaceBefore=4,
        spaceAfter=4,
        leftIndent=15
    )
    
    story = []
    
    # --- Title Page Header ---
    story.append(Paragraph("Knowledge Hub", title_style))
    story.append(Paragraph("Project Architecture, Workflow & Technical Documentation", subtitle_style))
    story.append(Spacer(1, 10))
    
    # Divider Line
    line_data = [['']]
    line_table = Table(line_data, colWidths=[doc.width], rowHeights=[2])
    line_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), primary_color),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(line_table)
    story.append(Spacer(1, 15))
    
    # --- Section 1: Real-World Problem Solved ---
    story.append(Paragraph("1. Real-World Problem Solved", h1_style))
    story.append(Paragraph(
        "Modern educational institutions and administrative bodies deal with a vast number of support guides, policies, "
        "and standard operating procedures that are scattered across different PDF files. This leads to several major issues in practice:",
        body_style
    ))
    story.append(Paragraph(
        "• <b>Administrative Complexity & Cognitive Load</b>: School staff face high administrative overhead for tasks like registration, "
        "Evening Study setup, attendance marking, and parent notifications. Finding answers in multiple documents is time-consuming.",
        bullet_style
    ))
    story.append(Paragraph(
        "• <b>Version Control Conflicts & Compliance Errors</b>: Policy documents are updated regularly. Older files become superseded "
        "by newer instructions (e.g. outdated notification rules). Staff members frequently follow old instructions because they are "
        "unaware that a newer version exists, resulting in institutional compliance issues.",
        bullet_style
    ))
    story.append(Paragraph(
        "• <b>Onboarding Friction</b>: Training new staff members is an intensive process, requiring them to learn administrative setups "
        "sequentially (e.g., login, session creation, registration, and attendance marking). Standard RAG systems struggle to build "
        "a cohesive multi-phase onboarding guide because information is fragmented across separate files.",
        bullet_style
    ))
    story.append(Paragraph(
        "The <b>Knowledge Hub</b> solves these problems by indexing all support documentation, automatically identifying superseded "
        "documents based on publication dates, providing a graph-based representation of knowledge connections, force-including related "
        "documents in prompt contexts, and offering a sequential multi-phase guide for comprehensive queries.",
        body_style
    ))
    story.append(Spacer(1, 10))
    
    # --- Section 2: Technology Stack ---
    story.append(Paragraph("2. Technology Stack", h1_style))
    techs = [
        ("Python 3", "The core runtime environment orchestrating document parsing, text chunking, retrieval, and inference flow."),
        ("Streamlit", "Used to construct the web user interface. Renders the interactive Control Panel, Stats, the Q&A Assistant, and warning banners with a premium layout (Plus Jakarta Sans)."),
        ("pdfplumber", "High-precision PDF extraction library. Parses raw text from PDF guides and extracts dates from headers (e.g. \"Last published at: [Date]\")."),
        ("NetworkX", "Mathematical network graph modeling library. Computes node degree connectivity to identify document hubs, establishes doc-to-concept and doc-to-doc edges, and calculates graph topology metrics."),
        ("PyVis", "An interactive network visualization engine. Compiles the NetworkX graph structure into an animated HTML document (docs/knowledge_graph.html) embedded within the app using continuous physics springs."),
        ("agentapi (Local Gemini Pro)", "Built-in, zero-key model client that invokes local language model conversations via CLI commands and polls JSONL transcripts for completion, bypassing external API keys."),
        ("OpenAI Client (NVIDIA Llama 3.3)", "Integration with OpenAI API endpoints to call remote Llama 3.3. Configured with model-aware system prompts and additional critical safety rules."),
        ("ReportLab", "PDF document compiling engine used to generate this technical report.")
    ]
    for title, desc in techs:
        story.append(Paragraph(f"• <b>{title}</b>: {desc}", bullet_style))
    story.append(Spacer(1, 10))
    
    # --- Section 3: Unique Features & Innovations ---
    story.append(Paragraph("3. Unique & Innovative Features", h1_style))
    features = [
        ("Graphify Knowledge Graph Layer", "Automatically builds an interactive network map of the knowledge base. Concept nodes (Indigo), active document nodes (Green), and superseded document nodes (Red) are mapped. Sizing represents node degree, making the most connected nodes (hubs) appear visually larger."),
        ("Concept-Enhanced Retrieval & Force-Inclusion", "Matches query terms to system concepts (e.g., 'Notifications', 'Evening Study'). Puts a massive score boost (+1000) on all paragraphs belonging to concept-connected documents, ensuring they bypass standard keyword scoring and are force-included in the LLM's context budget."),
        ("Automatic Version Alert Banners", "If a document utilized to formulate the AI response is marked as superseded, the system prints a prominent warnings banner in the UI alerting the administrator, providing the newer version name and publication date."),
        ("Sequential Onboarding Pipeline (Full Scan)", "Detects complex onboarding queries (e.g., 'new employee complete guide') and splits them into a 3-step sequential RAG query: Phase 1 (Registration), Phase 2 (Evening Study), and Phase 3 (Attendance & Notifications). Results are merged with clear visual checkmarks."),
        ("Dual-Model Switcher", "Allows dynamic switching between local Gemini Pro and NVIDIA Llama 3.3. When Llama 3.3 is selected, a custom 6-rule system prompt is injected (date verification, superseded notifications, single-version disclaimer, and confidence scoring)."),
        ("Windows Command Line Prompt Optimization", "Bypasses command length limitations (~8,191 chars) in Windows CLI by cleaning and removing newlines in prompt strings, and scaling context limits (3,500 characters for simple queries, 8,000 for complex queries).")
    ]
    for title, desc in features:
        story.append(Paragraph(f"• <b>{title}</b>: {desc}", bullet_style))
    story.append(Spacer(1, 10))
    
    # --- Section 4: Step-by-Step Model Workflow ---
    story.append(Paragraph("4. Step-by-Step Model Workflow", h1_style))
    steps = [
        ("Step 1: Document Parsing & Date Extraction", 
         "Indexer (indexer.py) reads PDF files in the /docs folder. It utilizes <i>pdfplumber</i> to extract text. It scans for <code>Last published at: [Date]</code> headers and parses dates into YYYY-MM-DD. Filename date patterns serve as fallback."),
        
        ("Step 2: Version Control Resolution", 
         "Documents are grouped by topic. The indexer compares publish dates. The newest document is marked <b>Active</b>. A custom rule is applied where only <code>notification-categories-2024-07-27.pdf</code> is marked <b>Superseded</b> (by the newer notification guide), while others (like staff-first-time-setup) are kept active. Results are written to <b>knowledge_index.json</b>."),
        
        ("Step 3: Graph Compilation", 
         "A NetworkX graph is built. Edges are drawn between documents and the 7 system concepts they mention. Document nodes sharing the same topic are connected. PyVis builds <b>docs/knowledge_graph.html</b> using continuous physics layouts."),
        
        ("Step 4: Classification & RAG Retrieval", 
         "When a query is entered, the engine detects its type (Simple, Complex, or Full Scan). The query is checked against concept keywords. Connected documents receive a +1000 weight boost, force-loading them into the context budget (3,500/8,000 chars)."),
        
        ("Step 5: Multi-Model Inference Dispatch", 
         "The prompt is sanitized of literal newlines for shell-safety. For Gemini, <code>agentapi.bat</code> initiates local execution, and the engine polls the transcript log. For Llama 3.3, it uses the OpenAI SDK, appending the confidence score system prompt."),
        
        ("Step 6: UI Rendering & Attribution", 
         "The Q&A engine extracts citations. The UI displays the response, a model badge, warning alerts for superseded documents, and a <b>Graph nodes used</b> suffix. The main layout shows a tabbed window splitting Q&A and the interactive network graph, alongside sidebar stats.")
    ]
    for title, desc in steps:
        story.append(Paragraph(f"<b>{title}</b>", bold_body_style))
        story.append(Paragraph(desc, body_style))
        story.append(Spacer(1, 2))
        
    story.append(Spacer(1, 10))
    
    # --- Section 5: Directory Structure ---
    story.append(Paragraph("5. Project Directory Structure", h1_style))
    structure_text = """knowledge-base/
├── docs/                               # Documents folder
│   ├── 1-access-setup-2026-02-23.pdf
│   ├── knowledge_graph.html            # Compiled interactive PyVis HTML
│   └── ... (other support guides)
├── src/
│   ├── app.py                          # Streamlit UI, tabs, and sidebar stats
│   ├── indexer.py                      # PDF processor, override version control, & graph builder
│   └── qa_engine.py                    # Classification, RAG retrieval, and model clients
├── requirements.txt                    # Python libraries (networkx, pyvis, streamlit, pdfplumber)
├── knowledge_index.json                # Structured json store containing content & metadata
├── generate_pdf.py                     # Script compiling this documentation
└── project_documentation.pdf            # Compiled documentation PDF (this file)"""
    
    lines = structure_text.split('\n')
    for line in lines:
        formatted_line = line.replace(' ', '&nbsp;')
        story.append(Paragraph(formatted_line, code_style))
        
    doc.build(story)
    print("PDF successfully generated at:", PDF_PATH)

if __name__ == "__main__":
    generate_pdf()
