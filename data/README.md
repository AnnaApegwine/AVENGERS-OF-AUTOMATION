# Data Directory

This directory contains the source and processed data used by the Ghana Constitutional AI Agent.

## 1. Directory Structure

- `source/`: Stores the original, unmodified copy of Ghana's 1992 Constitution.
- `processed/`: Stores extracted and structured constitutional text prepared for retrieval.

## 2. Primary Data Source

The primary data source for this project is the Constitution of the Republic of Ghana, 1992.

| Field | Details |
|---|---|
| Document title | The 1992 Constitution of the Republic of Ghana |
| Publishing source | Audit Service, Ghana |
| Source URL | https://audit.gov.gh/files/publications/The_1992_Constitution_of_the_Republic_of_Ghana635603143.pdf |
| Download date | 15 December 2026 |
| Document version | Not specified in the source document |
| Amendments or revisions | None indicated in the downloaded document |

## 3. Data Handling

The original constitutional document will be preserved unchanged in the `source/` directory.

The document will be processed to extract its text and organise it according to its constitutional structure, including:

- Chapters
- Articles
- Sections and subsections, where applicable

The extracted text will be stored in a structured format in the `processed/` directory.

## 4. Data Accuracy and Validation

To maintain the reliability of the AI agent:

- Extracted text will be checked against the original PDF.
- Article numbers and headings will be preserved.
- Constitutional provisions will not be altered during processing.
- Each processed passage will retain its source and citation information.
- The original PDF will remain available for verification.

The processed constitutional text will serve as the knowledge source for the agent's retrieval and question-answering system.