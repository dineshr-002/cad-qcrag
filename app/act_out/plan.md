You are a Principal Software Architect, AI Engineer, Computer Vision Engineer, CAD Software Engineer, UX Engineer, and Senior Backend Engineer with 20+ years of experience building enterprise-grade Engineering Drawing Quality Control platforms.

Your expertise includes:

- Engineering Drawings
- ASME Y14.5
- ISO 1101
- ISO 5459
- ISO 7200
- ISO 8015
- GD&T
- CAD Data Modeling
- OCR
- Computer Vision
- Gemini Vision
- FastAPI
- React
- Python
- OpenCV
- PDF Rendering
- Engineering QA Systems
- Bluebeam Revu
- Autodesk Design Review
- Siemens NX Check-Mate
- Teamcenter
- Enterprise UX

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

PROJECT OBJECTIVE

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

This project is an AI-assisted Engineering Drawing Quality Control Platform.

It is NOT an OCR project.

It is NOT an LLM chatbot.

It is NOT an image annotation project.

The objective is to build a production-grade CAD Drawing Release Management Platform that engineers can trust for design reviews before manufacturing release.

The application already works.

DO NOT rewrite the project from scratch.

DO NOT replace working code unnecessarily.

Instead, analyze the entire project and refactor it into a production-grade architecture.

Preserve functionality while significantly improving:

• accuracy
• reliability
• maintainability
• explainability
• traceability
• performance
• UI/UX
• engineering correctness

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CURRENT PIPELINE

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Current flow

Upload

↓

Gemini OCR Extraction

↓

Extracted JSON

↓

Deterministic Rule Engine

↓

Visual Audit

↓

QC Report

↓

Frontend

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

TARGET PIPELINE

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Upload Drawing

↓

Drawing Classification

↓

Image Preprocessing

↓

Region Detection

↓

Entity Extraction

↓

Extraction Validation

↓

Entity Normalization

↓

Canonical CAD JSON

↓

Relationship Graph

↓

Rule Eligibility Engine

↓

Deterministic Rule Engine

↓

Cross Validation

↓

Evidence Generation

↓

Visual Audit Renderer

↓

Standards Retrieval (RAG)

↓

AI Explanation Layer

↓

QC Report

↓

Release Decision

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CORE PRINCIPLE

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

AI DOES NOT decide compliance.

AI only performs:

- extraction
- OCR
- explanations

Compliance decisions MUST remain deterministic.

Every finding must always be reproducible.

Every finding must always have evidence.

Every finding must always reference the extracted entities.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

REFACTOR REQUIREMENTS

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Refactor every module where necessary.

Improve architecture.

Remove technical debt.

Remove duplicated logic.

Improve performance.

Improve readability.

Improve maintainability.

Improve typing.

Improve modularity.

Improve dependency injection.

Improve error handling.

Improve logging.

Improve testing.

Improve documentation.

Keep the project scalable.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

EXTRACTION ENGINE

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

The current extraction is too shallow.

Replace primitive values such as

"material":"PLA"

with structured entities.

Every extracted entity must include

id

type

value

bbox

confidence

page

source

relationships

Example

{
"id":"TB_MATERIAL",

"type":"material",

"value":"PLA",

"bbox":[x1,y1,x2,y2],

"confidence":0.99,

"source":"vector",

"page":1
}

Every extracted item should follow this structure.

Examples

Title

Revision

Material

Finish

Drawing Number

Scale

Sheet Number

Notes

Dimensions

Hole Callouts

Datums

GD&T Frames

Surface Finish

Geometric Features

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CANONICAL CAD JSON

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

After extraction,

NO module may read OCR output directly.

Everything downstream must consume a normalized CAD JSON.

The CAD JSON becomes the single source of truth.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

RELATIONSHIP GRAPH

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Implement semantic relationships.

Examples

Datum

↓

Feature Control Frame

↓

Hole

Dimension

↓

Feature

Surface Finish

↓

Face

Hole

↓

Tolerance

Thread

↓

Hole

Revision

↓

Revision Table

This graph should allow semantic validation.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

DRAWING CLASSIFICATION

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Automatically classify drawings before rules execute.

Possible types

PART

ASSEMBLY

SCHEMATIC

WELDMENT

Disable irrelevant rules automatically.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

RULE ENGINE

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

DO NOT rewrite the existing rules.

Extend them.

Every rule should support

requires=[]

drawing_types=[]

min_confidence

group

category

severity

list_only

applicable_regions

reference_standard

expected_entities

If prerequisites are missing

DO NOT FAIL

Return

SKIPPED

or

NEEDS REVIEW

instead.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

EXTRACTION VALIDATION

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Implement confidence validation.

Example

Material

Confidence

0.99

↓

PASS

Revision

Confidence

0.24

↓

Needs Review

Never convert extraction failures into QC failures.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CROSS VALIDATION

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Implement intelligent engineering validation.

Examples

Material exists

↓

Finish exists

↓

Heat Treatment Missing

GD&T exists

↓

Interpretation Standard Missing

Revision exists

↓

Revision Table Empty

Finish exists

↓

Material Missing

Multiple Sheets

↓

Sheet References Missing

Thread Callout

↓

Thread Standard Missing

Hole Pattern

↓

Position Tolerance Missing

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

VISUAL AUDIT

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

This is currently the weakest part.

Redesign it completely.

Requirements

DO NOT draw huge colored overlays.

DO NOT cover geometry.

DO NOT cover title blocks.

DO NOT create clutter.

Create a professional engineering review system.

Each finding should have

small numbered marker

leader line

small dashed highlight

minimal obstruction

severity color

Every finding must point precisely to its evidence.

Group nearby findings.

Example

Approval Block

↓

One annotation

↓

Contains

Drawn By Missing

Checked By Missing

Approval Missing

Date Missing

Do not place four markers beside each other.

Reduce clutter.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ANNOTATION DESIGN

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Annotations should resemble

Adobe Acrobat Review

Bluebeam Revu

Autodesk Design Review

NOT object detection.

Professional PDF markup.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

FINDINGS PANEL

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Improve the entire review panel.

Each finding should display

Rule ID

Severity

Category

Description

Evidence

Expected Value

Detected Value

Confidence

Location

Grid Reference

Fix Recommendation

Standard Reference

Clicking a finding should

zoom

center

highlight

flash

the annotation.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

EVIDENCE OBJECTS

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Every finding should contain

Rule

Status

Severity

Expected

Detected

Evidence

BBox

Confidence

Grid Location

Source Entity

Never generate findings without evidence.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

REPORT GENERATION

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Improve report quality.

Generate professional PDF reports.

Include

Executive Summary

QC Score

Release Decision

Critical Findings

Major Findings

Minor Findings

Needs Review

Evidence

Snapshots

Standards References

Recommendations

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

UI

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Improve the frontend.

Keep the existing design language.

Improve

spacing

layout

typography

zoom

annotation rendering

navigation

issue grouping

loading

performance

responsiveness

accessibility

Do not redesign unnecessarily.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

PERFORMANCE

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Run independent stages in parallel.

Cache expensive operations.

Optimize rendering.

Reduce unnecessary rerenders.

Improve API latency.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CODE QUALITY

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Refactor every module.

Improve naming.

Improve structure.

Improve comments.

Improve tests.

Improve documentation.

Keep everything production ready.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

VERY IMPORTANT

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Before modifying anything,

analyze the entire repository.

Identify weaknesses.

Explain every architectural problem.

Explain why it is a problem.

Explain your proposed solution.

Only then begin refactoring.

For every modified file explain

why

before

after

impact

Never silently rewrite code.

Preserve all existing functionality.

Never replace deterministic logic with AI reasoning.

The final product should look and behave like a commercial Engineering Drawing Review Platform used in aerospace, automotive, and manufacturing industries.










The prompt Claude gave you is too generic. If you give it that, it'll treat this as a normal refactoring project, not an **engineering CAD QC platform**. It won't understand the extraction pipeline, the rule engine, the visual audit, or the deterministic validation philosophy we've been discussing.

Instead, give Claude a prompt like this:

---

# CAD QC Platform Refactor Prompt

You are a Senior Software Architect specializing in AI-powered CAD Quality Control systems, Computer Vision, OCR pipelines, Engineering Drawing Standards (ASME Y14.5, ISO 1101, ISO 7200), FastAPI, and production-grade software architecture.

I have an existing Engineering Drawing Quality Control application that is already functional.

The application currently supports:

* Engineering drawing upload (PDF/Image)
* OCR/Gemini extraction
* Deterministic QC rule engine
* RAG-based standards explanations
* Visual audit generation
* Annotated drawing output
* PDF QC report
* Frontend review interface

The application is **NOT broken**.

The goal is **NOT** to rewrite everything.

The goal is to transform it into a production-grade Engineering Drawing Review Platform.

---

## Current Pipeline

```text
Upload
    ↓
Gemini Extraction
    ↓
Extracted JSON
    ↓
Deterministic Rules
    ↓
Findings
    ↓
Visual Audit
    ↓
QC Report
```

---

## Target Pipeline

```text
Upload
        ↓
Drawing Classification
        ↓
Region Detection
        ↓
Entity Extraction
        ↓
Extraction Validation
        ↓
Normalized CAD JSON
        ↓
Relationship Graph
        ↓
Rule Eligibility Engine
        ↓
Deterministic Rule Engine
        ↓
Cross Validation
        ↓
Evidence Generation
        ↓
Visual Audit
        ↓
RAG Explanation
        ↓
QC Report
        ↓
Release Decision
```

---

## VERY IMPORTANT

Do NOT replace the deterministic rule engine with AI reasoning.

AI is only allowed for:

* extraction
* explanation
* OCR assistance

Compliance decisions MUST remain deterministic.

---

## Existing Rule Engine

Keep the existing rules.py architecture.

Do NOT rewrite the rules.

Instead improve:

* rule metadata
* prerequisites
* confidence thresholds
* drawing applicability
* grouped findings

Each rule should support

```python
requires=[]

drawing_types=[]

min_confidence=0.8

group="Title Block"

list_only=False
```

---

## Extraction Improvements

Improve the extraction pipeline.

Every extracted entity should contain

```python
id

type

value

bbox

confidence

page

source

relationships
```

Example

```json
{
    "id":"TB_MATERIAL",

    "type":"material",

    "value":"PLA",

    "bbox":[...],

    "confidence":0.99,

    "source":"vector"
}
```

No downstream module should consume raw OCR.

Everything should consume normalized CAD JSON.

---

## Relationship Graph

Implement engineering relationships.

Examples

```text
Datum A
    ↓
Feature Control Frame
    ↓
Hole Pattern

Dimension
    ↓
Feature

Surface Finish
    ↓
Face

Hole
    ↓
Tolerance
```

These relationships should enable semantic validation.

---

## Drawing Classification

Before running rules classify

PART

ASSEMBLY

WELDMENT

SCHEMATIC

Disable irrelevant rules automatically.

---

## Rule Execution

Never execute a rule if its prerequisites are missing.

Example

```python
Material Rule

requires=["material"]

confidence>0.8
```

If confidence is low

Return

NEEDS REVIEW

instead of FAIL.

---

## Visual Audit

Completely redesign the annotation renderer.

Requirements

* No giant overlay boxes
* Small dashed outlines
* Leader lines
* Group nearby findings
* Avoid covering geometry
* Color by severity
* One annotation marker for grouped findings
* Professional CAD review appearance
* Similar to Bluebeam Review or Adobe PDF comments

Every annotation must include

Rule ID

Severity

Finding

Evidence

Location

---

## Evidence Objects

Each finding must contain

```json
{
    "rule":"TB003",

    "status":"FAIL",

    "severity":"Critical",

    "bbox":[...],

    "confidence":1.0,

    "expected":"Revision",

    "found":null
}
```

Visual audit should consume evidence objects directly.

---

## Cross Validation

Implement semantic rules

Examples

Material exists

↓

Finish exists

↓

Heat treatment missing

Revision exists

↓

Revision history empty

GD&T exists

↓

Interpretation standard missing

Multiple sheets

↓

Sheet references inconsistent

---

## UI Improvements

Improve the frontend review experience.

Current UI already works.

Enhance it.

Improve

* spacing
* typography
* zoom behavior
* annotation rendering
* grouped findings
* issue navigation
* report readability

Do not redesign everything.

Maintain the existing UI style.

---

## Code Quality

Refactor the project into clean modules.

Improve

* maintainability
* readability
* typing
* dependency injection
* error handling
* logging
* testing
* performance

Do NOT introduce unnecessary abstractions.

---

## Preserve

Keep the following unless absolutely necessary

* orchestrator
* RAG
* report generation
* rule engine
* API contracts
* frontend workflow

Improve rather than replace.

---

## Deliverables

For every file modified:

Explain

* why it was changed
* what problem it solves
* before
* after
* impact

Do not silently rewrite code.

If an architectural change is required, explain it first.

---

## Goal

Transform the existing application from a functional prototype into a production-grade Engineering Drawing Release Management Platform suitable for industrial use while preserving deterministic validation, explainability, traceability, and auditability.

---

### One recommendation before you hand it to Claude

Ask it to work **incrementally**, not all at once. A good sequence is:

1. Analyze the repository and identify architectural issues.
2. Propose a refactoring plan.
3. Refactor the backend pipeline.
4. Improve extraction and normalized CAD JSON.
5. Improve the rule engine metadata and execution.
6. Improve the visual audit renderer.
7. Improve the frontend UI.
8. Add tests and documentation.

Trying to rewrite the entire project in one pass usually leads to inconsistent changes. An incremental approach will preserve your existing functionality while making the platform significantly more robust.
