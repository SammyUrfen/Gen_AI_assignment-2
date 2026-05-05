# Website Cloner Agent CLI

A terminal-based Python AI agent that clones web pages with a structured reasoning loop: `START -> THINK -> TOOL -> OBSERVE -> OUTPUT`. The agent autonomously fetches web content, reasons about design patterns, and generates responsive clones.

Built to work with any OpenAI-compatible LLM endpoint (OpenAI, Google, Together, local models, etc.).

## Features

- Interactive agent loop in the terminal
- Works with any OpenAI-compatible API endpoint
- Fetches and analyzes live web pages using curl
- Creates responsive HTML/CSS/JS clones with semantic markup
- Generates mobile-first responsive designs with media queries
- Adds interactivity via vanilla JavaScript
- Auto-opens final output in your browser
- Modular, testable tool system

## Project Structure

```
Website Cloner Agent CLI/
├── main.py                   # Agent loop, LLM integration, reasoning engine
├── tools.py                  # File I/O and shell execution tools
├── prompts/
│   └── scaler_prompt.txt     # System prompt (agent behavior & JSON contract)
├── output/
│   ├── index.html            # Generated page markup
│   ├── style.css             # Responsive styles
│   └── script.js             # Interactivity
├── .env                      # Configuration (git-ignored)
├── .env.example              # Configuration template
├── requirements.txt          # Python dependencies
└── README.md                 # This file
```

## Setup

1. **Clone or download** this repository.

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure your LLM endpoint:**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` with your API credentials:
   - `API_KEY` - your API key
   - `BASE_URL` - your OpenAI-compatible endpoint URL
   - `MODEL` - model name (e.g., `gpt-4`, `gpt-3.5-turbo`, `gemma-2-27b`)
   - `MAX_STEPS` - max reasoning loop iterations (default 30)

## Usage

### Interactive Mode

```bash
python main.py
```

You'll be prompted to enter tasks:
```
Agent> clone the homepage of github.com into output/
Agent> quit
```

### Task Mode

```bash
python main.py --task "Clone the homepage of example.com"
```

### Help

```bash
python main.py --help
```

## Testing Output

The agent automatically opens `output/index.html` in your browser when complete.

For manual testing with a local server:

```bash
python -m http.server 8000 -d output
```

Then visit: `http://localhost:8000`

**Verify responsiveness:**
- Desktop: Full layout with proper spacing and typography
- Tablet (768px): Layout adapts to medium screens  
- Mobile (< 768px): Single-column layout, optimized for touch

## Configuration (.env)

| Variable | Required | Default | Notes |
|----------|----------|---------|-------|
| `API_KEY` | Yes | — | Your LLM provider's API key |
| `BASE_URL` | Yes | — | OpenAI-compatible endpoint (e.g., `https://api.openai.com/v1`) |
| `MODEL` | Yes | — | Model identifier (e.g., `gpt-4o-mini`, `gemini-pro`, `mistral-7b`) |
| `MAX_STEPS` | No | 30 | Maximum reasoning loop iterations |

### Tested Providers

- **OpenAI**: `https://api.openai.com/v1` with models like `gpt-4`, `gpt-3.5-turbo`
- **Google**: `https://generativelanguage.googleapis.com/v1beta/openai/` with `gemini-2-flash`
- **Together AI**: `https://api.together.xyz/v1` with open-source models
- **Local LLMs**: Any OpenAI-compatible server (Ollama, LM Studio, etc.)

## How It Works

1. **START**: Agent receives a cloning task (e.g., "clone github.com")
2. **THINK**: Reasons about what tools to use and in what order
3. **TOOL**: Executes curl, creates files, or reads existing files
4. **OBSERVE**: Analyzes tool output and updates its understanding
5. **OUTPUT**: Returns JSON with results or requests feedback
6. **REFINE**: Iterates THINK→TOOL→OBSERVE until quality gates pass

Quality gates ensure the generated page includes:
- Semantic HTML (`<header>`, `<main>`, `<footer>`)
- Responsive design (CSS `@media` queries)
- Interactive behavior (JavaScript `addEventListener`)

## Notes

- Generates front-end only (no server required)
- Works with any OpenAI-compatible LLM
- Modular design makes it easy to add new tools
- Perfect for learning or rapid prototyping
- Suitable for submission as a college project
