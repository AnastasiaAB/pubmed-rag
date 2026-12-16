# PubMed RAG

Retrieval-augmented question answering over PubMed abstracts, with an automated evaluation harness.

> Status: work in progress.

## Goal

Build a RAG pipeline over a focused PubMed corpus and measure it properly: retrieval quality and answer quality are evaluated separately, and design choices (chunking, retriever, reranking) are compared against a baseline rather than assumed.

## Pipeline

1. **Pull data**: NCBI E-utilities, raw XML saved to `data/raw/`
2. **Clean and chunk**: parse XML into structured records, split into chunks
3. **Index**: build keyword and/or dense retrieval indexes
4. **RAG pipeline**: retrieve, then generate an answer grounded in the retrieved abstracts
5. **Evaluate**: retrieval metrics and answer-quality metrics on a fixed question set in `eval/`

## Repository layout

```
├── data/
│   ├── raw/          # raw PubMed XML (not committed)
│   └── processed/    # parsed and chunked data (not committed)
├── src/              # pipeline scripts, numbered in run order
├── eval/             # question set, evaluation results
├── notebooks/        # exploration and error analysis
├── requirements.txt
└── .env.example
```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then fill in NCBI_EMAIL
```

## Usage

Scripts live in `src/` and are run in numeric order. Details will be added as each step is built.

## Results

_To be added._

## Limitations

_To be added._

## License

MIT
