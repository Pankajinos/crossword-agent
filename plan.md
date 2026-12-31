Act as an AI engineering mentor. I am building a self-improving daily news crossword agent system for an assignment using **Python, LangChain, and Google Generative AI (`langchain-google-genai`)**.

Guide me **chapter by chapter, step by step**. Give me **only ONE chapter at a time** with clean, minimal code, exact file structure, and a verification test before I ask you for the next chapter.

### Assignment Requirements (Strict Constraints)
- **Grid:** 9×9 grid, `#` for empty cells, uppercase `A-Z` only.
- **Words:** Exactly 8 words per puzzle, all connected (single connected component), length 3–9 letters, 1-indexed `row`/`col` from top-left.
- **Source Grounding:** Every answer and clue comes from that day's news. Each word's `source.published_date` must match `news_date`.
- **Topics:** `sports`, `entertainment`, `current_affairs`, or `other`.
- **Output Format:** Must match `sample_puzzle.json` and pass `python check_puzzle.py <file>.json`.
- **Automation:** One single CLI command must run the full **5-round self-improvement loop** (5 different days of news) with zero manual edits between rounds, plus a separate command for the **final 3-day unseen test run** (`final-1`, `final-2`, `final-3`).

---

### Versioned Configuration Snapshot (`configs/v{n}.json`)
Pin the full execution snapshot in every version so every puzzle is reproducible:
{
  "version": 1,
  "parent_version": null,
  "prompt_version": "v1",
  "model_name": "gemini-helium",
  "temperature": 0.4,
  "hint_difficulty": 2,          // 1 (direct definition/fact) to 5 (tricky/indirect)
  "word_rarity": 2,              // 1 (common news terms) to 5 (specific/rare article terms)
  "word_length_range": [4, 7],   // ideal length for easier 9×9 intersections
  "topic_quotas": {              // total must equal 8; min 1, max 3 per main category
    "sports": 2,
    "entertainment": 3,
    "current_affairs": 3,
    "other": 0
  },
  "headline_hint_balance": 0.6,  // probability non-specialty clues are solvable from headline alone
  "clue_max_words": 14,
  "score": null,                 // distance penalty from target [5, 6] across all 3 personas (0 = perfect)
  "status": "active",            // "active" | "best" | "reverted"
  "changelog": "Initial baseline config"
}

---

### Chapter-by-Chapter Roadmap

#### MILESTONE 1: News-to-Crossword Generator
- **Chapter 1: News Ingestion & Local Cache**
  - Fetch daily news from a free API (use The Guardian Open Platform for full article text + categories, or NewsData.io/GNews with local caching).
  - Save raw articles per date into `data/news/{YYYY-MM-DD}.json` containing `title`, `url`, `published_date`, `content`, and raw category.
- **Chapter 2: Article Labeling & Topic Normalization**
  - Use LangChain + Gemini structured output to map every article to `sports`, `entertainment`, `current_affairs`, or `other`, filtering out duplicates and low-substance articles.
- **Chapter 3: Versioned Config & Snapshot Manager**
  - Implement loading, validating (sum of quotas == 8, bounds checking), saving, and incrementing `configs/v{n}.json` (including `prompt_version`, `model_name`, `temperature`).
  - Include helper functions to retrieve the **best-scoring prior config** and append structured entries to `logs/improvement_log.json`.
- **Chapter 4: Word Pool & Clue Generation Agent**
  - Given `configs/v{n}.json` and that day's labeled articles, use Gemini to extract candidate words (`A-Z`, length within range, rarity controlled by `word_rarity`) and generate clues (difficulty controlled by `hint_difficulty`).
  - Store in a structured word pool with `{word, clue, topic, source: {title, url, published_date}}`.
- **Chapter 5: Deterministic 9×9 Crossword Engine**
  - Build a pure-Python deterministic grid placer (no LLM inside placement logic) that takes 8 candidate words and tries to place them all connected inside a 9×9 grid.
  - On failure, return **descriptive, actionable errors** (e.g., `"NO_INTERSECTION: 'BUDGET' shares no valid crossing letter with placed words"`, `"GRID_OVERFLOW: placing 'CHAMPION' exceeds 9x9 bounds"`, `"COLLISION: invalid adjacent letters creating accidental 2-letter words"`).
- **Chapter 6: Retry & Self-Correcting Word Selection Loop (Milestone 1 Complete)**
  - Select 8 words matching `topic_quotas`. Run the deterministic engine.
  - If it fails, feed the descriptive error back to the LLM selector (or deterministic swapper) to replace the offending word(s) from the word pool. Repeat up to `N` attempts until a valid puzzle JSON matching `sample_puzzle.json` is built and passes `check_puzzle.py`.

#### MILESTONE 2: Player Agents & Self-Improvement Loop
- **Chapter 7: Three Stateless Player Personas**
  - Build 3 independent LangChain player agents with **no memory across puzzles** and **no access to answers**:
    - `sports_fan`: full articles for `sports`, headlines only for others, gives up after **3 consecutive misses**.
    - `entertainment_fan`: full articles for `entertainment`, headlines only for others, gives up after **4 consecutive misses**.
    - `current_affairs_fan`: full articles for `current_affairs`, headlines only for others, gives up after **6 consecutive misses**.
  - Record every attempt in order (specialty words attempted first, then others), `gave_up` boolean, `words_solved`, and optional structured feedback (e.g., which clues were too vague or too obvious).
- **Chapter 8: Analytics, Accuracy Matrix & Target Scoring**
  - Compute per-round metrics: `words_solved` per persona vs. target band `[5, 6]`, per-topic accuracy matrix (rows = personas, cols = topics), `gave_up` rate, and a deterministic **distance-to-target penalty score**:
    - `0` penalty for solving 5 or 6 words; otherwise `min(|solved - 5|, |solved - 6|)`.
    - Sum across all 3 personas (lower is better; `0` = all three personas hit `[5, 6]`).
- **Chapter 9: Self-Improving Creator Updater (with Sliding Window & Rollback)**
  - **Sliding window:** Pass the **last 2–3 rounds' stats**, accuracy matrices, and persona feedback (not just the single previous round) to the Creator Meta-Agent to prevent overreacting to one odd news day.
  - **Keep vs. rollback:** Compare the current round's target-distance score against the best prior config. If the current config regresses, mark it `"reverted"` in `logs/improvement_log.json` and branch `v{n+1}.json` from the **best-scoring prior config** instead of compounding a bad tweak.
  - Output `v{n+1}.json` + a clear `rationale` explaining what changed and why.
- **Chapter 10: One-Command Orchestrator (5 Training Rounds + 3 Final Runs)**
  - Build `run_training.py` to execute 5 consecutive rounds on 5 distinct days automatically, logging each round (including config version, parent version, score, keep/rollback decision, and changes made) to `logs/improvement_log.json`.
  - Build `run_final.py` to freeze the **best-scoring config** (not blindly `v5`) and generate `final-1.json`, `final-2.json`, and `final-3.json` on 3 unseen days, automatically validating all 3 with `check_puzzle.py`.

Start now with **Chapter 1 only**. Include the project folder structure and setup instructions (`requirements.txt`, `.env` keys).