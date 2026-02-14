from fastapi import FastAPI, APIRouter, HTTPException, Request
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Dict, Any, Optional, Set
import uuid
from datetime import datetime, timezone
import networkx as nx
import random

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# ============== IMMUNE SYSTEM GRAPH SETUP ==============

# List of all immune scenarios
SCENARIOS = [
    "Extracellular bacteria",
    "Intracellular bacteria",
    "Viruses",
    "Fungi",
    "Protozoa parasites",
    "Helminths/worms",
    "Transplantation",
    "Cancer"
]

# Build the master immune mindmap graph
G = nx.DiGraph()

def add_node(graph, name, kind, scenarios, notes=""):
    """Add a node to the graph with attributes"""
    if isinstance(scenarios, str):
        scenarios = [scenarios]
    graph.add_node(name, kind=kind, scenarios=set(scenarios), notes=notes)

def add_edge(graph, src, dst, rel, scenarios, notes=""):
    """Add an edge to the graph with attributes"""
    if isinstance(scenarios, str):
        scenarios = [scenarios]
    graph.add_edge(src, dst, rel=rel, scenarios=set(scenarios), notes=notes)

# HIGH-LEVEL ANCHORS
add_node(G, "Pathogen/Antigen", "Anchor", SCENARIOS, "Entry point - foreign material or aberrant cells")
add_node(G, "Barrier defenses", "Anchor", SCENARIOS, "Physical and chemical barriers")
add_node(G, "Innate sensing (PRRs)", "Anchor", SCENARIOS, "Pattern recognition receptors")
add_node(G, "Inflammation", "Anchor", SCENARIOS, "Acute inflammatory response")
add_node(G, "Antigen presentation", "Anchor", SCENARIOS, "Processing and presenting antigens to T cells")
add_node(G, "Adaptive immunity", "Anchor", SCENARIOS, "Specific, memory-forming immune response")
add_node(G, "Regulation/Resolution", "Anchor", SCENARIOS, "Controlling and resolving immune responses")

# CORE CELLS
add_node(G, "Neutrophil", "Cell", ["Extracellular bacteria", "Fungi"], "First responder phagocyte")
add_node(G, "Macrophage", "Cell", SCENARIOS, "Phagocyte, APC, cytokine producer")
add_node(G, "Dendritic cell (DC)", "Cell", SCENARIOS, "Professional APC, bridges innate and adaptive")
add_node(G, "NK cell", "Cell", ["Viruses", "Cancer", "Intracellular bacteria"], "Innate lymphoid cell, kills infected/tumor cells")
add_node(G, "B cell / Plasma cell", "Cell", SCENARIOS, "Antibody production")
add_node(G, "CD4 T cell (naïve)", "Cell", SCENARIOS, "Helper T cell precursor")
add_node(G, "CD8 T cell (naïve)", "Cell", ["Viruses", "Cancer", "Intracellular bacteria", "Transplantation"], "Cytotoxic T cell precursor")
add_node(G, "Th1", "Cell", ["Intracellular bacteria", "Viruses", "Protozoa parasites"], "IFN-γ producing helper")
add_node(G, "Th2", "Cell", ["Helminths/worms"], "IL-4/5/13 producing helper")
add_node(G, "Th17", "Cell", ["Extracellular bacteria", "Fungi"], "IL-17 producing helper")
add_node(G, "Tfh", "Cell", SCENARIOS, "Follicular helper, supports B cells")
add_node(G, "Treg", "Cell", SCENARIOS, "Regulatory T cell, suppresses immunity")
add_node(G, "Eosinophil", "Cell", ["Helminths/worms"], "Granule-releasing cell for parasites")
add_node(G, "Mast cell / Basophil", "Cell", ["Helminths/worms"], "Histamine and IL-4 release")

# KEY MOLECULES / PROCESSES
add_node(G, "TLR (Toll-like receptors)", "PRR", SCENARIOS, "Recognizes PAMPs")
add_node(G, "NOD-like receptors", "PRR", ["Intracellular bacteria"], "Cytosolic sensing")
add_node(G, "RIG-I / MDA5", "PRR", ["Viruses"], "Cytosolic viral RNA sensors")
add_node(G, "Dectin-1", "PRR", ["Fungi"], "Fungal β-glucan receptor")

# CYTOKINES
add_node(G, "IL-1β", "Cytokine", SCENARIOS, "Pro-inflammatory, fever")
add_node(G, "TNF-α", "Cytokine", SCENARIOS, "Pro-inflammatory, vascular activation")
add_node(G, "IL-6", "Cytokine", SCENARIOS, "Acute phase response")
add_node(G, "IL-12", "Cytokine", ["Intracellular bacteria", "Viruses", "Protozoa parasites"], "Th1 differentiation")
add_node(G, "IFN-γ", "Cytokine", ["Intracellular bacteria", "Viruses", "Cancer", "Protozoa parasites"], "Macrophage activation")
add_node(G, "Type I IFN (α/β)", "Cytokine", ["Viruses"], "Antiviral state")
add_node(G, "IL-4", "Cytokine", ["Helminths/worms"], "Th2 differentiation")
add_node(G, "IL-5", "Cytokine", ["Helminths/worms"], "Eosinophil activation")
add_node(G, "IL-13", "Cytokine", ["Helminths/worms"], "Mucus production, alternative macrophage activation")
add_node(G, "IL-17", "Cytokine", ["Extracellular bacteria", "Fungi"], "Neutrophil recruitment")
add_node(G, "IL-23", "Cytokine", ["Extracellular bacteria", "Fungi"], "Th17 maintenance")
add_node(G, "IL-10", "Cytokine", SCENARIOS, "Anti-inflammatory, Treg-associated")
add_node(G, "TGF-β", "Cytokine", SCENARIOS, "Regulatory, tissue repair")
add_node(G, "IL-2", "Cytokine", SCENARIOS, "T cell growth factor")
add_node(G, "IL-21", "Cytokine", SCENARIOS, "Tfh cytokine, B cell help")

# CHEMOKINES
add_node(G, "CXCL8 (IL-8)", "Chemokine", ["Extracellular bacteria", "Fungi"], "Neutrophil chemoattractant")
add_node(G, "CCL2 (MCP-1)", "Chemokine", SCENARIOS, "Monocyte recruitment")

# COMPLEMENT
add_node(G, "Complement (C3b)", "Complement", ["Extracellular bacteria", "Fungi"], "Opsonization")
add_node(G, "Complement (MAC)", "Complement", ["Extracellular bacteria"], "Membrane attack complex")

# ANTIBODIES
add_node(G, "IgM", "Antibody", SCENARIOS, "Primary response, complement activation")
add_node(G, "IgG", "Antibody", SCENARIOS, "Main serum Ig, opsonization, ADCC")
add_node(G, "IgA", "Antibody", SCENARIOS, "Mucosal immunity")
add_node(G, "IgE", "Antibody", ["Helminths/worms"], "Parasite defense, mast cell activation")

# MHC MOLECULES
add_node(G, "MHC class I", "MHC", ["Viruses", "Cancer", "Intracellular bacteria", "Transplantation"], "Presents endogenous peptides to CD8")
add_node(G, "MHC class II", "MHC", SCENARIOS, "Presents exogenous peptides to CD4")
add_node(G, "Cross-presentation", "Process", ["Viruses", "Cancer"], "DCs present exogenous Ag on MHC-I")

# EFFECTOR MECHANISMS
add_node(G, "Phagocytosis", "Effector", ["Extracellular bacteria", "Fungi", "Intracellular bacteria"], "Engulfment and destruction")
add_node(G, "ROS / NO", "Effector", ["Extracellular bacteria", "Fungi", "Intracellular bacteria"], "Reactive oxygen/nitrogen species")
add_node(G, "NETs", "Effector", ["Extracellular bacteria", "Fungi"], "Neutrophil extracellular traps")
add_node(G, "Perforin / Granzyme", "Effector", ["Viruses", "Cancer", "Intracellular bacteria"], "Cytotoxic granule contents")
add_node(G, "ADCC", "Effector", ["Viruses", "Cancer", "Helminths/worms"], "Antibody-dependent cell cytotoxicity")
add_node(G, "Neutralization", "Effector", SCENARIOS, "Antibody blocks pathogen binding")

# TRANSPLANTATION-SPECIFIC
add_node(G, "Alloantigen (donor HLA)", "Transplant", ["Transplantation"], "Foreign MHC molecules")
add_node(G, "Hyperacute rejection", "Transplant", ["Transplantation"], "Pre-existing antibodies")
add_node(G, "Acute rejection", "Transplant", ["Transplantation"], "T cell-mediated")
add_node(G, "Chronic rejection", "Transplant", ["Transplantation"], "Fibrosis, antibody-mediated")
add_node(G, "Immunosuppression", "Transplant", ["Transplantation"], "Drugs to prevent rejection")

# CANCER-SPECIFIC
add_node(G, "Tumor antigen", "Cancer", ["Cancer"], "Neoantigens, overexpressed self")
add_node(G, "PD-1 / PD-L1", "Cancer", ["Cancer"], "Checkpoint pathway")
add_node(G, "CTLA-4", "Cancer", ["Cancer"], "Checkpoint pathway")
add_node(G, "Checkpoint inhibitors", "Cancer", ["Cancer"], "Therapeutic antibodies")
add_node(G, "CAR-T cells", "Cancer", ["Cancer"], "Engineered T cells")
add_node(G, "Tumor-infiltrating lymphocytes", "Cancer", ["Cancer"], "T cells in tumor microenvironment")

# ============== EDGES ==============

# From Pathogen/Antigen
add_edge(G, "Pathogen/Antigen", "Barrier defenses", "blocked by", SCENARIOS)
add_edge(G, "Pathogen/Antigen", "Innate sensing (PRRs)", "detected by", SCENARIOS)

# PRR activation
add_edge(G, "Innate sensing (PRRs)", "TLR (Toll-like receptors)", "includes", SCENARIOS)
add_edge(G, "Innate sensing (PRRs)", "NOD-like receptors", "includes", ["Intracellular bacteria"])
add_edge(G, "Innate sensing (PRRs)", "RIG-I / MDA5", "includes", ["Viruses"])
add_edge(G, "Innate sensing (PRRs)", "Dectin-1", "includes", ["Fungi"])

# PRR to cytokines
add_edge(G, "TLR (Toll-like receptors)", "IL-1β", "induces", SCENARIOS)
add_edge(G, "TLR (Toll-like receptors)", "TNF-α", "induces", SCENARIOS)
add_edge(G, "TLR (Toll-like receptors)", "IL-6", "induces", SCENARIOS)
add_edge(G, "TLR (Toll-like receptors)", "IL-12", "induces", ["Intracellular bacteria", "Viruses", "Protozoa parasites"])
add_edge(G, "RIG-I / MDA5", "Type I IFN (α/β)", "induces", ["Viruses"])
add_edge(G, "Dectin-1", "IL-23", "induces", ["Fungi"])

# Inflammation
add_edge(G, "IL-1β", "Inflammation", "drives", SCENARIOS)
add_edge(G, "TNF-α", "Inflammation", "drives", SCENARIOS)
add_edge(G, "IL-6", "Inflammation", "drives", SCENARIOS)
add_edge(G, "Inflammation", "CXCL8 (IL-8)", "releases", ["Extracellular bacteria", "Fungi"])
add_edge(G, "Inflammation", "CCL2 (MCP-1)", "releases", SCENARIOS)

# Cell recruitment
add_edge(G, "CXCL8 (IL-8)", "Neutrophil", "recruits", ["Extracellular bacteria", "Fungi"])
add_edge(G, "CCL2 (MCP-1)", "Macrophage", "recruits", SCENARIOS)

# Neutrophil effector functions
add_edge(G, "Neutrophil", "Phagocytosis", "performs", ["Extracellular bacteria", "Fungi"])
add_edge(G, "Neutrophil", "ROS / NO", "produces", ["Extracellular bacteria", "Fungi"])
add_edge(G, "Neutrophil", "NETs", "releases", ["Extracellular bacteria", "Fungi"])

# Macrophage functions
add_edge(G, "Macrophage", "Phagocytosis", "performs", ["Extracellular bacteria", "Fungi", "Intracellular bacteria"])
add_edge(G, "Macrophage", "ROS / NO", "produces", ["Extracellular bacteria", "Fungi", "Intracellular bacteria"])
add_edge(G, "Macrophage", "MHC class II", "expresses", SCENARIOS)
add_edge(G, "Macrophage", "IL-12", "produces", ["Intracellular bacteria", "Viruses", "Protozoa parasites"])
add_edge(G, "IFN-γ", "Macrophage", "activates", ["Intracellular bacteria", "Viruses", "Protozoa parasites"])

# Dendritic cell functions
add_edge(G, "Dendritic cell (DC)", "MHC class I", "expresses", ["Viruses", "Cancer", "Intracellular bacteria", "Transplantation"])
add_edge(G, "Dendritic cell (DC)", "MHC class II", "expresses", SCENARIOS)
add_edge(G, "Dendritic cell (DC)", "Cross-presentation", "performs", ["Viruses", "Cancer"])
add_edge(G, "Dendritic cell (DC)", "Antigen presentation", "performs", SCENARIOS)
add_edge(G, "Dendritic cell (DC)", "IL-12", "produces", ["Intracellular bacteria", "Viruses", "Protozoa parasites"])

# NK cell functions
add_edge(G, "NK cell", "Perforin / Granzyme", "releases", ["Viruses", "Cancer", "Intracellular bacteria"])
add_edge(G, "NK cell", "IFN-γ", "produces", ["Viruses", "Cancer", "Intracellular bacteria"])
add_edge(G, "Type I IFN (α/β)", "NK cell", "activates", ["Viruses"])
add_edge(G, "IL-12", "NK cell", "activates", ["Viruses", "Intracellular bacteria"])

# Antigen presentation to T cells
add_edge(G, "Antigen presentation", "Adaptive immunity", "initiates", SCENARIOS)
add_edge(G, "MHC class I", "CD8 T cell (naïve)", "presents to", ["Viruses", "Cancer", "Intracellular bacteria", "Transplantation"])
add_edge(G, "MHC class II", "CD4 T cell (naïve)", "presents to", SCENARIOS)

# CD4 T cell differentiation
add_edge(G, "CD4 T cell (naïve)", "Th1", "differentiates to", ["Intracellular bacteria", "Viruses", "Protozoa parasites"])
add_edge(G, "CD4 T cell (naïve)", "Th2", "differentiates to", ["Helminths/worms"])
add_edge(G, "CD4 T cell (naïve)", "Th17", "differentiates to", ["Extracellular bacteria", "Fungi"])
add_edge(G, "CD4 T cell (naïve)", "Tfh", "differentiates to", SCENARIOS)
add_edge(G, "CD4 T cell (naïve)", "Treg", "differentiates to", SCENARIOS)
add_edge(G, "IL-12", "Th1", "drives", ["Intracellular bacteria", "Viruses", "Protozoa parasites"])
add_edge(G, "IL-4", "Th2", "drives", ["Helminths/worms"])
add_edge(G, "IL-23", "Th17", "maintains", ["Extracellular bacteria", "Fungi"])

# Th cell cytokine production
add_edge(G, "Th1", "IFN-γ", "produces", ["Intracellular bacteria", "Viruses", "Protozoa parasites"])
add_edge(G, "Th2", "IL-4", "produces", ["Helminths/worms"])
add_edge(G, "Th2", "IL-5", "produces", ["Helminths/worms"])
add_edge(G, "Th2", "IL-13", "produces", ["Helminths/worms"])
add_edge(G, "Th17", "IL-17", "produces", ["Extracellular bacteria", "Fungi"])
add_edge(G, "Tfh", "IL-21", "produces", SCENARIOS)
add_edge(G, "Treg", "IL-10", "produces", SCENARIOS)
add_edge(G, "Treg", "TGF-β", "produces", SCENARIOS)

# IL-17 effects
add_edge(G, "IL-17", "Neutrophil", "recruits", ["Extracellular bacteria", "Fungi"])
add_edge(G, "IL-17", "CXCL8 (IL-8)", "induces", ["Extracellular bacteria", "Fungi"])

# CD8 T cell (CTL)
add_edge(G, "CD8 T cell (naïve)", "Perforin / Granzyme", "produces", ["Viruses", "Cancer", "Intracellular bacteria", "Transplantation"])
add_edge(G, "IL-2", "CD8 T cell (naïve)", "expands", ["Viruses", "Cancer", "Intracellular bacteria", "Transplantation"])

# IL-2 general T cell effects (supports T cell proliferation in all scenarios)
add_edge(G, "CD4 T cell (naïve)", "IL-2", "produces", SCENARIOS)  # Activated CD4 T cells produce IL-2
add_edge(G, "IL-2", "Th1", "supports proliferation", ["Intracellular bacteria", "Viruses", "Protozoa parasites"])
add_edge(G, "IL-2", "Th2", "supports proliferation", ["Helminths/worms"])
add_edge(G, "IL-2", "Th17", "supports proliferation", ["Extracellular bacteria", "Fungi"])
add_edge(G, "IL-2", "Treg", "maintains", SCENARIOS)  # IL-2 is critical for Treg survival

# B cell and antibody
add_edge(G, "Tfh", "B cell / Plasma cell", "helps", SCENARIOS)
add_edge(G, "IL-21", "B cell / Plasma cell", "promotes", SCENARIOS)
add_edge(G, "B cell / Plasma cell", "IgM", "produces", SCENARIOS)
add_edge(G, "B cell / Plasma cell", "IgG", "produces", SCENARIOS)
add_edge(G, "B cell / Plasma cell", "IgA", "produces", SCENARIOS)
add_edge(G, "B cell / Plasma cell", "IgE", "produces", ["Helminths/worms"])
add_edge(G, "IL-4", "IgE", "class switch to", ["Helminths/worms"])

# Antibody functions
add_edge(G, "IgG", "Neutralization", "performs", SCENARIOS)
add_edge(G, "IgG", "ADCC", "mediates", ["Viruses", "Cancer"])
add_edge(G, "IgG", "Complement (C3b)", "activates", ["Extracellular bacteria"])
add_edge(G, "IgM", "Complement (C3b)", "activates", ["Extracellular bacteria"])
add_edge(G, "IgM", "Complement (MAC)", "activates", ["Extracellular bacteria"])
add_edge(G, "IgE", "Mast cell / Basophil", "activates", ["Helminths/worms"])
add_edge(G, "IgE", "ADCC", "mediates", ["Helminths/worms"])
add_edge(G, "Complement (C3b)", "Phagocytosis", "enhances", ["Extracellular bacteria", "Fungi"])

# Helminths/worms specific
add_edge(G, "IL-5", "Eosinophil", "activates", ["Helminths/worms"])
add_edge(G, "Eosinophil", "ADCC", "performs", ["Helminths/worms"])
add_edge(G, "Mast cell / Basophil", "IL-4", "releases", ["Helminths/worms"])

# Regulatory / Resolution
add_edge(G, "IL-10", "Regulation/Resolution", "promotes", SCENARIOS)
add_edge(G, "TGF-β", "Regulation/Resolution", "promotes", SCENARIOS)
add_edge(G, "Treg", "Regulation/Resolution", "mediates", SCENARIOS)

# Transplantation edges
add_edge(G, "Alloantigen (donor HLA)", "Dendritic cell (DC)", "recognized by", ["Transplantation"])
add_edge(G, "Dendritic cell (DC)", "CD4 T cell (naïve)", "activates", ["Transplantation"])
add_edge(G, "Dendritic cell (DC)", "CD8 T cell (naïve)", "activates", ["Transplantation"])
add_edge(G, "CD8 T cell (naïve)", "Acute rejection", "mediates", ["Transplantation"])
add_edge(G, "B cell / Plasma cell", "Hyperacute rejection", "causes", ["Transplantation"])
add_edge(G, "B cell / Plasma cell", "Chronic rejection", "contributes to", ["Transplantation"])
add_edge(G, "Immunosuppression", "Treg", "enhances", ["Transplantation"])
add_edge(G, "Immunosuppression", "Acute rejection", "prevents", ["Transplantation"])

# Cancer edges
add_edge(G, "Tumor antigen", "Dendritic cell (DC)", "captured by", ["Cancer"])
add_edge(G, "Cross-presentation", "CD8 T cell (naïve)", "activates", ["Cancer"])
add_edge(G, "CD8 T cell (naïve)", "Tumor-infiltrating lymphocytes", "becomes", ["Cancer"])
add_edge(G, "Tumor-infiltrating lymphocytes", "Perforin / Granzyme", "releases", ["Cancer"])
add_edge(G, "PD-1 / PD-L1", "Tumor-infiltrating lymphocytes", "inhibits", ["Cancer"])
add_edge(G, "CTLA-4", "CD4 T cell (naïve)", "inhibits", ["Cancer"])
add_edge(G, "Checkpoint inhibitors", "PD-1 / PD-L1", "blocks", ["Cancer"])
add_edge(G, "Checkpoint inhibitors", "CTLA-4", "blocks", ["Cancer"])
add_edge(G, "CAR-T cells", "Tumor antigen", "targets", ["Cancer"])
add_edge(G, "NK cell", "ADCC", "performs", ["Cancer"])
add_edge(G, "IgG", "NK cell", "activates for ADCC", ["Cancer"])

# Virus specific
add_edge(G, "Type I IFN (α/β)", "MHC class I", "upregulates", ["Viruses"])

# ============== HELPER FUNCTIONS ==============

def scenario_subgraph(graph, scenario):
    """Get subgraph for a specific scenario"""
    # Get nodes that belong to this scenario or are anchors
    nodes = [
        n for n, d in graph.nodes(data=True)
        if scenario in d.get("scenarios", set()) or d.get("kind") == "Anchor"
    ]
    
    # Get edges that belong to this scenario
    edges = [
        (u, v) for u, v, d in graph.edges(data=True)
        if scenario in d.get("scenarios", set())
    ]
    
    # Build subgraph
    H = nx.DiGraph()
    for n in nodes:
        H.add_node(n, **graph.nodes[n])
    for u, v in edges:
        if u in H.nodes and v in H.nodes:
            H.add_edge(u, v, **graph.edges[u, v])
    
    return H

def get_graph_data(graph):
    """Convert networkx graph to JSON-serializable format for frontend"""
    nodes = []
    for n, d in graph.nodes(data=True):
        node_data = {
            "id": n,
            "label": n,
            "kind": d.get("kind", ""),
            "scenarios": list(d.get("scenarios", [])),
            "notes": d.get("notes", "")
        }
        nodes.append(node_data)
    
    edges = []
    for u, v, d in graph.edges(data=True):
        edge_data = {
            "from": u,
            "to": v,
            "rel": d.get("rel", ""),
            "scenarios": list(d.get("scenarios", [])),
            "notes": d.get("notes", "")
        }
        edges.append(edge_data)
    
    return {"nodes": nodes, "edges": edges}

# ============== PATHWAY DATA ==============

PATHWAYS = {
    "Extracellular bacteria": [
        "Pathogen entry → Barrier breach",
        "TLR recognition on macrophage/DC",
        "IL-1β, TNF-α, IL-6 secretion",
        "Neutrophil recruitment via IL-8",
        "Phagocytosis + ROS + NETs",
        "DC migration → MHC-II presentation",
        "Th17 differentiation (IL-23)",
        "IL-17 amplifies neutrophil recruitment",
        "Tfh helps B cells → IgM/IgG",
        "Complement opsonization/MAC lysis"
    ],
    "Intracellular bacteria": [
        "Pathogen infects macrophage",
        "NOD receptor detection",
        "IL-12 production by macrophage/DC",
        "NK cell activation → IFN-γ",
        "DC presents on MHC-I & MHC-II",
        "Th1 differentiation",
        "Th1 produces IFN-γ",
        "IFN-γ activates macrophage killing",
        "CD8 T cell cytotoxicity (Perforin/Granzyme)",
        "Resolution via Treg / IL-10"
    ],
    "Viruses": [
        "Virus infects host cell",
        "RIG-I / MDA5 detects viral RNA",
        "Type I IFN (α/β) produced",
        "Antiviral state induced in neighbors",
        "NK cell activated, kills infected cells",
        "DC cross-presents viral Ag on MHC-I",
        "CD8 CTL expansion (IL-2)",
        "CTL kills infected cells (Perforin/Granzyme)",
        "Th1 support → IFN-γ",
        "B cell → Neutralizing IgG, ADCC"
    ],
    "Fungi": [
        "Fungal cell wall detected",
        "Dectin-1 recognizes β-glucan",
        "IL-23 and IL-1β secretion",
        "Neutrophil recruitment (IL-8)",
        "Phagocytosis + ROS + NETs",
        "DC → MHC-II presentation",
        "Th17 differentiation",
        "IL-17 sustains neutrophil influx",
        "Complement opsonization (C3b)",
        "Resolution / Treg control"
    ],
    "Protozoa parasites": [
        "Protozoan invades host cells",
        "TLR recognition",
        "IL-12 from macrophage/DC",
        "Th1 differentiation",
        "IFN-γ activates macrophage",
        "ROS / NO kills intracellular parasite",
        "CD8 CTL contributes",
        "Antibody neutralization",
        "Chronic infection may evade immunity",
        "Treg balance prevents immunopathology"
    ],
    "Helminths/worms": [
        "Large multicellular parasite detected",
        "Epithelial alarmins (IL-33, TSLP)",
        "DC promotes Th2 differentiation",
        "Th2 produces IL-4, IL-5, IL-13",
        "IL-4 → IgE class switch",
        "IgE binds mast cell / basophil",
        "Mast cell degranulation, histamine",
        "IL-5 activates eosinophils",
        "Eosinophil ADCC damages worm",
        "IL-13 → mucus, smooth-muscle contraction expels worm"
    ],
    "Transplantation": [
        "Donor organ with foreign HLA (alloantigen)",
        "Recipient DC presents alloantigen",
        "Direct & indirect allorecognition",
        "CD4 & CD8 T cell activation",
        "CD8 CTL → acute cellular rejection",
        "B cell → anti-HLA antibodies",
        "Hyperacute rejection (if pre-sensitized)",
        "Chronic rejection (fibrosis)",
        "Immunosuppression drugs given",
        "Treg induction for tolerance"
    ],
    "Cancer": [
        "Tumor cells express neoantigens",
        "DC captures tumor antigen",
        "Cross-presentation on MHC-I",
        "CD8 T cell priming",
        "Tumor-infiltrating lymphocytes (TIL) attack",
        "NK cell recognizes missing self",
        "IFN-γ enhances MHC-I on tumor",
        "Tumor upregulates PD-L1 → T cell exhaustion",
        "Checkpoint inhibitors restore CTL",
        "CAR-T cells engineered for specific Ag"
    ]
}

# ============== QUIZ DATA ==============

# Quiz items organized by category for more comprehensive testing
QUIZ_CATEGORIES = {
    "Cytokines & Their Functions": [
        ("IFN-γ", ["Antiviral state", "Macrophage activation", "Eosinophil recruitment", "IgE class switch"], "Macrophage activation"),
        ("IL-4", ["Neutrophil recruitment", "Th2 differentiation & IgE switch", "CTL expansion", "Fever induction"], "Th2 differentiation & IgE switch"),
        ("IL-17", ["Eosinophil activation", "Antiviral response", "Neutrophil recruitment", "B cell class switch"], "Neutrophil recruitment"),
        ("Type I IFN (α/β)", ["Macrophage activation", "Antiviral state", "Th17 differentiation", "Complement activation"], "Antiviral state"),
        ("IL-5", ["Neutrophil chemotaxis", "Eosinophil activation", "NK cell activation", "Treg induction"], "Eosinophil activation"),
        ("IL-12", ["Th2 differentiation", "Th1 differentiation", "IgE production", "Mucus secretion"], "Th1 differentiation"),
        ("IL-1β", ["Anti-inflammatory", "Pro-inflammatory & fever", "Antibody production", "Eosinophil activation"], "Pro-inflammatory & fever"),
        ("TNF-α", ["Regulatory function", "Pro-inflammatory & vascular activation", "B cell help", "Antiviral state"], "Pro-inflammatory & vascular activation"),
        ("IL-6", ["Treg differentiation", "Acute phase response", "IgE switch", "Cytotoxicity"], "Acute phase response"),
        ("IL-10", ["Pro-inflammatory", "Anti-inflammatory/regulatory", "Neutrophil recruitment", "Complement activation"], "Anti-inflammatory/regulatory"),
        ("TGF-β", ["Pro-inflammatory", "Regulatory & tissue repair", "Chemotaxis", "Complement lysis"], "Regulatory & tissue repair"),
        ("IL-21", ["Neutrophil activation", "Tfh cytokine & B cell help", "Macrophage killing", "Antiviral response"], "Tfh cytokine & B cell help"),
        ("IL-23", ["Th1 maintenance", "Th17 maintenance", "Th2 differentiation", "CTL expansion"], "Th17 maintenance"),
        ("IL-13", ["Neutrophil recruitment", "Mucus production & alternative macrophage activation", "CTL function", "Complement activation"], "Mucus production & alternative macrophage activation"),
        ("IL-2", ["B cell differentiation", "T cell growth & expansion", "Eosinophil activation", "Inflammation"], "T cell growth & expansion"),
    ],
    "Cells & Their Roles": [
        ("Neutrophil", ["Antibody production", "First responder phagocyte", "Antigen presentation", "Regulatory function"], "First responder phagocyte"),
        ("Macrophage", ["Only antibody production", "Phagocyte & APC & cytokine producer", "Only T cell activation", "Only complement activation"], "Phagocyte & APC & cytokine producer"),
        ("Dendritic cell (DC)", ["Antibody production", "Professional APC bridging innate and adaptive", "Direct pathogen killing only", "Complement activation"], "Professional APC bridging innate and adaptive"),
        ("NK cell", ["Antibody production", "Kills infected/tumor cells (innate lymphoid)", "Antigen presentation", "Phagocytosis"], "Kills infected/tumor cells (innate lymphoid)"),
        ("Th1", ["IL-4/IL-5 production", "IFN-γ production for intracellular pathogens", "IgE class switch", "Eosinophil activation"], "IFN-γ production for intracellular pathogens"),
        ("Th2", ["IFN-γ production", "IL-4/IL-5/IL-13 for helminth defense", "Neutrophil recruitment", "CTL function"], "IL-4/IL-5/IL-13 for helminth defense"),
        ("Th17", ["Antiviral response", "IL-17 production for extracellular pathogens", "IgE production", "Regulatory function"], "IL-17 production for extracellular pathogens"),
        ("Tfh", ["Cytotoxic function", "Follicular helper supporting B cells", "Phagocytosis", "Innate immunity only"], "Follicular helper supporting B cells"),
        ("Treg", ["Pro-inflammatory", "Regulatory T cell suppressing immunity", "Antibody production", "Pathogen killing"], "Regulatory T cell suppressing immunity"),
        ("Eosinophil", ["Neutrophil function", "Granule release for parasite defense", "Antigen presentation", "Antibody production"], "Granule release for parasite defense"),
        ("Mast cell / Basophil", ["Phagocytosis", "Histamine & IL-4 release", "Antigen presentation", "CTL function"], "Histamine & IL-4 release"),
        ("B cell / Plasma cell", ["T cell activation", "Antibody production", "Phagocytosis", "Direct pathogen killing"], "Antibody production"),
    ],
    "Antibodies & Complement": [
        ("IgM", ["Mucosal immunity", "Primary response & complement activation", "Parasite defense", "Late response antibody"], "Primary response & complement activation"),
        ("IgG", ["Primary response only", "Main serum Ig, opsonization & ADCC", "Mucosal immunity only", "Mast cell activation"], "Main serum Ig, opsonization & ADCC"),
        ("IgA", ["Complement activation", "Mucosal immunity", "Mast cell activation", "ADCC only"], "Mucosal immunity"),
        ("IgE", ["Mucosal immunity", "Parasite defense & mast cell activation", "Complement activation", "Opsonization"], "Parasite defense & mast cell activation"),
        ("Complement (C3b)", ["Cell lysis", "Opsonization", "Antibody production", "T cell activation"], "Opsonization"),
        ("Complement (MAC)", ["Opsonization", "Membrane attack complex & cell lysis", "Chemotaxis only", "Antibody production"], "Membrane attack complex & cell lysis"),
    ],
    "Effector Mechanisms": [
        ("Perforin/Granzyme", ["Opsonization", "Target cell apoptosis (cytotoxic)", "Antibody production", "Inflammation"], "Target cell apoptosis (cytotoxic)"),
        ("Phagocytosis", ["Antibody production", "Engulfment & destruction of pathogens", "T cell activation", "Complement activation"], "Engulfment & destruction of pathogens"),
        ("ROS / NO", ["Antibody production", "Reactive species for pathogen killing", "Antigen presentation", "B cell help"], "Reactive species for pathogen killing"),
        ("NETs", ["Antibody traps", "Neutrophil extracellular traps", "T cell activation", "Complement cascade"], "Neutrophil extracellular traps"),
        ("ADCC", ["Antibody production", "Antibody-dependent cell cytotoxicity", "Complement only", "Phagocytosis only"], "Antibody-dependent cell cytotoxicity"),
        ("Neutralization", ["Cell killing", "Antibody blocks pathogen binding", "Complement activation", "T cell help"], "Antibody blocks pathogen binding"),
    ],
    "Pattern Recognition": [
        ("TLR (Toll-like receptors)", ["Antibody receptors", "Recognizes PAMPs on pathogens", "T cell receptors", "Complement receptors"], "Recognizes PAMPs on pathogens"),
        ("NOD-like receptors", ["Surface receptors", "Cytosolic sensing of intracellular bacteria", "Antibody receptors", "Complement receptors"], "Cytosolic sensing of intracellular bacteria"),
        ("RIG-I / MDA5", ["Bacterial sensors", "Cytosolic viral RNA sensors", "Fungal receptors", "Parasite detectors"], "Cytosolic viral RNA sensors"),
        ("Dectin-1", ["Viral receptor", "Fungal β-glucan receptor", "Bacterial receptor", "Parasite receptor"], "Fungal β-glucan receptor"),
    ],
    "MHC & Antigen Presentation": [
        ("MHC class I", ["Presents to CD4 T cells", "Presents endogenous peptides to CD8 T cells", "Antibody presentation", "Complement activation"], "Presents endogenous peptides to CD8 T cells"),
        ("MHC class II", ["Presents to CD8 T cells", "Presents exogenous peptides to CD4 T cells", "Only on B cells", "Complement activation"], "Presents exogenous peptides to CD4 T cells"),
        ("Cross-presentation", ["B cell function", "DCs present exogenous Ag on MHC-I", "Antibody production", "Complement activation"], "DCs present exogenous Ag on MHC-I"),
    ],
    "Cancer Immunology": [
        ("PD-1 / PD-L1", ["T cell activation", "T cell exhaustion/inhibition checkpoint", "B cell help", "Complement activation"], "T cell exhaustion/inhibition checkpoint"),
        ("CTLA-4", ["T cell activation", "Checkpoint inhibiting T cell activation", "Antibody production", "NK cell activation"], "Checkpoint inhibiting T cell activation"),
        ("Checkpoint inhibitors", ["Suppress immunity", "Block PD-1/CTLA-4 to restore T cell function", "Activate tumors", "Inhibit NK cells"], "Block PD-1/CTLA-4 to restore T cell function"),
        ("CAR-T cells", ["Natural T cells", "Engineered T cells targeting tumor antigens", "Regulatory cells", "Antibody-producing cells"], "Engineered T cells targeting tumor antigens"),
        ("Tumor-infiltrating lymphocytes", ["B cells in tumor", "T cells in tumor microenvironment", "Macrophages only", "NK cells only"], "T cells in tumor microenvironment"),
    ],
    "Transplantation Immunology": [
        ("Alloantigen (donor HLA)", ["Self antigens", "Foreign MHC molecules triggering rejection", "Tumor antigens", "Pathogen antigens"], "Foreign MHC molecules triggering rejection"),
        ("Hyperacute rejection", ["T cell mediated", "Pre-existing antibodies cause immediate rejection", "Chronic process", "Regulatory response"], "Pre-existing antibodies cause immediate rejection"),
        ("Acute rejection", ["Antibody only", "T cell-mediated rejection", "No immune involvement", "Complement only"], "T cell-mediated rejection"),
        ("Chronic rejection", ["Immediate response", "Fibrosis & antibody-mediated long-term damage", "T cell only", "No immune involvement"], "Fibrosis & antibody-mediated long-term damage"),
        ("Immunosuppression", ["Enhances rejection", "Drugs to prevent rejection", "Activates T cells", "Promotes inflammation"], "Drugs to prevent rejection"),
    ],
    "Pathogen-Specific Responses": [
        ("Extracellular bacteria response", ["Th2 & IgE", "Neutrophils, Th17, complement & antibodies", "CTL only", "NK cells only"], "Neutrophils, Th17, complement & antibodies"),
        ("Intracellular bacteria response", ["Th2 & eosinophils", "Th1, macrophage activation & CTL", "Antibodies only", "Complement only"], "Th1, macrophage activation & CTL"),
        ("Viral response", ["Th2 & IgE", "Type I IFN, NK cells, CTL & neutralizing antibodies", "Neutrophils only", "Eosinophils only"], "Type I IFN, NK cells, CTL & neutralizing antibodies"),
        ("Fungal response", ["Th2 & IgE", "Dectin-1, Th17, neutrophils & complement", "CTL only", "NK cells only"], "Dectin-1, Th17, neutrophils & complement"),
        ("Helminth/worm response", ["Th1 & CTL", "Th2, IgE, eosinophils & mast cells", "Neutrophils only", "Complement only"], "Th2, IgE, eosinophils & mast cells"),
    ],
}

# Flatten all quiz items for backward compatibility
QUIZ_ITEMS = []
for category, items in QUIZ_CATEGORIES.items():
    QUIZ_ITEMS.extend(items)

# ============== PYDANTIC MODELS ==============

class StatusCheck(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class StatusCheckCreate(BaseModel):
    client_name: str

class PathwaySubmission(BaseModel):
    scenario: str
    order: List[str]

class QuizSubmission(BaseModel):
    answers: Dict[str, str]  # molecule -> selected answer

class QuizScore(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_name: str
    score: int
    total: int
    percentage: float
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# ============== API ROUTES ==============

@api_router.get("/")
async def root():
    return {"message": "Immune System Mindmap API"}

@api_router.get("/scenarios")
async def get_scenarios():
    """Get list of all immune scenarios"""
    return {"scenarios": SCENARIOS}

@api_router.get("/graph")
async def get_full_graph():
    """Get the full immune system graph"""
    return get_graph_data(G)

@api_router.get("/graph/{scenario:path}")
async def get_scenario_graph(scenario: str):
    """Get graph filtered by scenario"""
    if scenario not in SCENARIOS:
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario}' not found")
    subgraph = scenario_subgraph(G, scenario)
    return get_graph_data(subgraph)

@api_router.get("/node-kinds")
async def get_node_kinds():
    """Get all unique node kinds"""
    kinds = set(d.get("kind", "") for _, d in G.nodes(data=True))
    return {"kinds": sorted(list(kinds))}

@api_router.get("/pathways")
async def get_pathways():
    """Get all pathway data for the ordering game"""
    return {"pathways": PATHWAYS}

@api_router.get("/pathway/{scenario:path}")
async def get_pathway(scenario: str, shuffle: bool = True, seed: Optional[int] = None):
    """Get pathway for specific scenario"""
    if scenario not in PATHWAYS:
        raise HTTPException(status_code=404, detail=f"Pathway for '{scenario}' not found")
    
    correct = PATHWAYS[scenario]
    if shuffle:
        if seed is not None:
            random.seed(seed)
        shuffled = correct.copy()
        random.shuffle(shuffled)
        return {"scenario": scenario, "steps": shuffled, "correct": correct}
    return {"scenario": scenario, "steps": correct, "correct": correct}

@api_router.post("/pathway/check")
async def check_pathway(submission: PathwaySubmission):
    """Check pathway ordering submission"""
    if submission.scenario not in PATHWAYS:
        raise HTTPException(status_code=404, detail=f"Pathway for '{submission.scenario}' not found")
    
    correct = PATHWAYS[submission.scenario]
    score = sum(1 for i, step in enumerate(submission.order) if i < len(correct) and step == correct[i])
    total = len(correct)
    
    results = []
    for i, step in enumerate(submission.order):
        is_correct = i < len(correct) and step == correct[i]
        results.append({
            "position": i + 1,
            "submitted": step,
            "correct": correct[i] if i < len(correct) else None,
            "is_correct": is_correct
        })
    
    return {
        "score": score,
        "total": total,
        "percentage": round(score / total * 100, 1),
        "results": results
    }

@api_router.get("/quiz")
async def get_quiz(shuffle: bool = True, seed: Optional[int] = None, count: int = 10):
    """Get quiz questions (random selection from all categories)"""
    items = QUIZ_ITEMS.copy()
    if shuffle:
        if seed is not None:
            random.seed(seed)
        random.shuffle(items)
    
    # Limit to count questions
    items = items[:count]
    
    questions = []
    for molecule, options, _ in items:
        shuffled_options = options.copy()
        if shuffle:
            random.shuffle(shuffled_options)
        questions.append({
            "molecule": molecule,
            "options": shuffled_options
        })
    
    return {"questions": questions, "total_available": len(QUIZ_ITEMS)}

@api_router.get("/quiz/categories")
async def get_quiz_categories():
    """Get list of all quiz categories"""
    categories = []
    for name, items in QUIZ_CATEGORIES.items():
        categories.append({
            "name": name,
            "question_count": len(items)
        })
    return {"categories": categories, "total_questions": len(QUIZ_ITEMS)}

@api_router.get("/quiz/category/{category_name}")
async def get_quiz_by_category(category_name: str, shuffle: bool = True, seed: Optional[int] = None):
    """Get quiz questions for a specific category"""
    if category_name not in QUIZ_CATEGORIES:
        raise HTTPException(status_code=404, detail=f"Category '{category_name}' not found")
    
    items = QUIZ_CATEGORIES[category_name].copy()
    if shuffle:
        if seed is not None:
            random.seed(seed)
        random.shuffle(items)
    
    questions = []
    for molecule, options, _ in items:
        shuffled_options = options.copy()
        if shuffle:
            random.shuffle(shuffled_options)
        questions.append({
            "molecule": molecule,
            "options": shuffled_options
        })
    
    return {"category": category_name, "questions": questions}

@api_router.post("/quiz/category/check")
async def check_category_quiz(category_name: str, submission: QuizSubmission):
    """Check quiz answers for a specific category"""
    if category_name not in QUIZ_CATEGORIES:
        raise HTTPException(status_code=404, detail=f"Category '{category_name}' not found")
    
    category_items = QUIZ_CATEGORIES[category_name]
    correct_answers = {molecule: answer for molecule, _, answer in category_items}
    
    score = 0
    results = []
    for molecule, _, correct in category_items:
        submitted = submission.answers.get(molecule, "")
        is_correct = submitted == correct
        if is_correct:
            score += 1
        results.append({
            "molecule": molecule,
            "submitted": submitted,
            "correct": correct,
            "is_correct": is_correct
        })
    
    total = len(category_items)
    return {
        "category": category_name,
        "score": score,
        "total": total,
        "percentage": round(score / total * 100, 1),
        "results": results
    }

@api_router.post("/quiz/check")
async def check_quiz(submission: QuizSubmission):
    """Check quiz answers"""
    correct_answers = {molecule: answer for molecule, _, answer in QUIZ_ITEMS}
    
    score = 0
    results = []
    for molecule, _, correct in QUIZ_ITEMS:
        submitted = submission.answers.get(molecule, "")
        is_correct = submitted == correct
        if is_correct:
            score += 1
        results.append({
            "molecule": molecule,
            "submitted": submitted,
            "correct": correct,
            "is_correct": is_correct
        })
    
    total = len(QUIZ_ITEMS)
    return {
        "score": score,
        "total": total,
        "percentage": round(score / total * 100, 1),
        "results": results
    }

@api_router.post("/quiz/save-score")
async def save_quiz_score(user_name: str, score: int, total: int):
    """Save quiz score to database"""
    score_entry = QuizScore(
        user_name=user_name,
        score=score,
        total=total,
        percentage=round(score / total * 100, 1)
    )
    doc = score_entry.model_dump()
    doc['timestamp'] = doc['timestamp'].isoformat()
    await db.quiz_scores.insert_one(doc)
    return score_entry

@api_router.get("/quiz/leaderboard")
async def get_leaderboard(limit: int = 10):
    """Get top quiz scores"""
    scores = await db.quiz_scores.find({}, {"_id": 0}).sort("percentage", -1).limit(limit).to_list(limit)
    for s in scores:
        if isinstance(s.get('timestamp'), str):
            s['timestamp'] = datetime.fromisoformat(s['timestamp'])
    return {"leaderboard": scores}

@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    status_dict = input.model_dump()
    status_obj = StatusCheck(**status_dict)
    doc = status_obj.model_dump()
    doc['timestamp'] = doc['timestamp'].isoformat()
    _ = await db.status_checks.insert_one(doc)
    return status_obj

@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    status_checks = await db.status_checks.find({}, {"_id": 0}).to_list(1000)
    for check in status_checks:
        if isinstance(check['timestamp'], str):
            check['timestamp'] = datetime.fromisoformat(check['timestamp'])
    return status_checks

@api_router.post("/visit")
async def log_visit(request: Request):
    """Log a page visit and return total count"""
    try:
        visitor_data = {
            "ip": request.client.host,
            "user_agent": request.headers.get("user-agent", "unknown"),
            "timestamp": datetime.now(timezone.utc),
            "path": request.query_params.get("path", "/")
        }
        await db.visitors.insert_one(visitor_data)
        count = await db.visitors.count_documents({})
        return {"success": True, "total_visits": count}
    except Exception as e:
        logger.error(f"Log visit error: {e}")
        return {"success": False, "total_visits": 0}

@api_router.get("/stats")
async def get_stats(limit: int = 100):
    """Get visit statistics and logs"""
    try:
        total_visits = await db.visitors.count_documents({})
        recent_visitors = await db.visitors.find({}, {"_id": 0}).sort("timestamp", -1).limit(limit).to_list(length=limit)
        return {
            "total_visits": total_visits,
            "recent_visitors": recent_visitors
        }
    except Exception as e:
        logger.error(f"Get stats error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ======================
# Security & CORS
# ======================

@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    # Hide the server information
    if "Server" in response.headers:
        del response.headers["Server"]
    return response

# Include the router in the main app
app.include_router(api_router)

# CORS configuration
origins = os.environ.get('CORS_ORIGINS', '*').split(',')
allow_all = "*" in origins or os.environ.get('CORS_ALLOW_ALL', 'true').lower() == 'true'

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if allow_all else origins,
    allow_credentials=not allow_all, # credentials cannot be used with "*"
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
