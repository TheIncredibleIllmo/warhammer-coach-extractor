# Ask.py Explanation

The `ask.py` script is a command-line tool designed to help users ask rules questions about Warhammer 40,000. It works by searching through a set of processed text files (parsed from PDFs) and then using an LLM (via Ollama) to provide an answer based solely on the relevant parts of those files.

## How it Works

### 1. Data Loading and Processing
*   **Data Source:** It reads text files from a directory defined in `DATA_DIR` (found in `common.py`).
*   **Filtering:** It excludes duplicate information (like basic rules) and can be filtered by **Faction** (using the `--faction` flag) to narrow down the search space.
*   **Chunking:** It splits large files into smaller chunks, typically one per PDF page. This is crucial because it allows the script to send only the relevant pieces of information to the model, rather than the entire rulebook.

### 2. Search Mechanism (BM25)
*   **Ranking:** Instead of relying solely on an LLM to "find" information, it uses a **BM25 (Best Matching 25)** ranking algorithm.
*   **Scoring:** It identifies keywords in the user's question, counts their occurrences in the text chunks, and calculates a score for each chunk based on term frequency and inverse document frequency.
*   **Retrieval:** It selects the top-scoring chunks (default is the top 6) to provide context for the answer.

### 3. LLM Interaction (Ollama)
*   **Contextual Awareness:** It takes the selected passages and sends them to an LLM (configured via `ollama`).
*   **Strict Instructions:** The system prompt instructs the model to:
    *   Act as a Warhammer 40,000 rules helper.
    *   Answer **only** from the provided passages.
    *   Name the specific files and pages used.
    *   Admit if the answer isn't in the text and **never guess**.
*   **Model Configuration:** It uses a low temperature (0.2) to ensure more deterministic and grounded answers.

## Usage Modes

*   **Single Question:** You can run it with a specific question: `python ask.py "How do I move a unit?"`
*   **Interactive Chat:** If you run it without arguments, it enters an interactive loop where you can ask multiple questions one after another.

## Key Components

| Function | Description |
| :--- | :--- |
| `words()` | Tokenizes text into words, removing common "stop words" (like 'the', 'is', etc.). |
| `load_chunks()` | Parses the text files and organizes them into searchable chunks. |
| `search()` | The engine that finds the most relevant rules based on keywords. |
| `answer()` | The coordinator that takes the search results, constructs the prompt, and calls the LLM. |
| `main()` | Handles command-line arguments (`--top`, `--faction`, `--legends`, etc.) and the interactive loop. |
