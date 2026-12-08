# [Project Title]: [Paper A Name] and [Paper B Name]

> **CSE 429: Computer Vision and Pattern Recognition**
> Department of Computer Science and Engineering, Egypt-Japan University of Science and Technology (E-JUST)
> Instructor: Dr. Ahmed Gomaa

**Status:** 🟡 Paper selection in progress

<!-- Replace everything in [brackets] and delete these comments before submission. -->

---

## Table of Contents

- [Overview](#overview)
- [Team](#team)
- [Paper A](#paper-a-name)
- [Paper B](#paper-b-name)
- [Comparison](#comparison)
- [Getting Started](#getting-started)
- [Conclusion and Future Work](#conclusion-and-future-work)
- [Deliverables](#deliverables)
- [References](#references)

---

## Overview

This project covers two papers: **[Paper A Name]** and **[Paper B Name]**. [1–2 sentences on the topic and why it matters.]

<!-- Teaser figure: save it as assets/teaser.png and uncomment the line below. -->
<!-- ![Project teaser](assets/teaser.png) -->

## Team

| Name | ID | Paper Review |
|------|----|--------------|
| Hassan Abouelgoud | 120230083 | [Link](reviews/member1.md) |
| Ahmed Rashed | 120230263 | [Link](reviews/member2.md) |
| Mairoun Meachel | 120230136 | [Link](reviews/member3.md) |
| Mohamed Ahmed | 120230118 | [Link](reviews/member4.md) |
| Nouran Wael | 120230140 | [Link](reviews/member5.md) |
| Mariem Farouk | 120230034 | [Link](reviews/member6.md) |

Each member writes their paper review independently. Implementation and evaluation are shared.

## Paper A: [Name]

| | |
|---|---|
| **Title** | [TBD] |
| **Authors** | [TBD] |
| **Venue / Year** | [TBD] |
| **Paper link** | [TBD] |
| **Official code** | [TBD] |
| **Code folder** | [`paper_a/`](paper_a/) |

### Problem
**Goal:** [TBD]  
**Input:** [TBD]  
**Output:** [TBD]

### Approach
[Key idea, pipeline and architecture.]

### Implementation
- **Existing code used:** [TBD]
- **Implemented by us:** [TBD]
- **Challenges and solutions:** [TBD]

### Dataset
[Name, source, size, split and preprocessing.]

### Experiments and Results
**Success criteria:** [TBD]

| Experiment | Metric | Result |
|------------|--------|--------|
| Baseline | [TBD] | – |
| Our implementation | [TBD] | – |
| Parameter study | [TBD] | – |

[Sample outputs, including successes and failures, and what they show.]

## Paper B: [Name]

| | |
|---|---|
| **Title** | [TBD] |
| **Authors** | [TBD] |
| **Venue / Year** | [TBD] |
| **Paper link** | [TBD] |
| **Official code** | [TBD] |
| **Code folder** | [`paper_b/`](paper_b/) |

### Problem
**Goal:** [TBD]  
**Input:** [TBD]  
**Output:** [TBD]

### Approach
[Key idea, pipeline and architecture.]

### Implementation
- **Existing code used:** [TBD]
- **Implemented by us:** [TBD]
- **Challenges and solutions:** [TBD]

### Dataset
[Name, source, size, split and preprocessing.]

### Experiments and Results
**Success criteria:** [TBD]

| Experiment | Metric | Result |
|------------|--------|--------|
| Baseline | [TBD] | – |
| Our implementation | [TBD] | – |
| Parameter study | [TBD] | – |

[Sample outputs, including successes and failures, and what they show.]

## Comparison

A comparison between the two papers is in [`comparison/`](comparison/README.md).

## Getting Started

> The structure and commands below are the planned layout. Update them once the code exists.

### Repository Structure

```
Dual-Project/
├── README.md
├── requirements.txt
├── .gitignore
├── assets/               # Figures for this README
├── data/
│   └── README.md         # Dataset files stay local
├── paper_a/
│   ├── README.md
│   ├── model.py
│   ├── train.py
│   └── results/
├── paper_b/
│   ├── README.md
│   ├── model.py
│   ├── train.py
│   └── results/
├── common/
│   ├── dataset.py
│   └── evaluate.py
├── comparison/
│   └── README.md
├── reviews/
│   └── member1.md ... member6.md
└── docs/
    ├── README.md
    └── proposal.md
```

### File Distribution

| Members | Responsibility | Files |
|---------|----------------|-------|
| 1, 2 | Paper A | `paper_a/` |
| 3, 4 | Paper B | `paper_b/` |
| 5 | Dataset and evaluation | `common/`, `data/`, `requirements.txt` |
| 6 | Comparison and documents | `comparison/`, `docs/`, `assets/`, `README.md` |
| Everyone | Individual review | `reviews/member[N].md` (own file only) |

### Installation

```bash
git clone [repository-url]
cd [repository-name]
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Usage

```bash
# Train
python paper_a/train.py --data data/
python paper_b/train.py --data data/

# Evaluate
python common/evaluate.py --method a --weights [path]
python common/evaluate.py --method b --weights [path]
```

## Conclusion and Future Work

[Main findings, limitations and ideas for improvement.]

## Deliverables

- [ ] 1-page proposal (10%)
- [ ] GitHub repository with code and documentation (50%)
- [ ] PDF project report in the repository (part of the 50%)
- [ ] Individual paper reviews
- [ ] Poster (poster and slides together: 40%)
- [ ] Presentation slides
- [ ] 2-minute summary video
- [ ] Live demo (encouraged)

## References

1. [Paper A citation]
2. [Paper B citation]
3. [Datasets]
4. [External code and libraries]
