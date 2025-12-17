# 🚀 VGen — AI-Powered Content Generation Pipeline

![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Status](https://img.shields.io/badge/status-active-success)
![Platform](https://img.shields.io/badge/platform-Linux-lightgrey)
![AI](https://img.shields.io/badge/AI-LLM%20%7C%20Diffusion-orange)

VGen is a **modular, multi-agent AI pipeline** for transforming raw educational content (PDFs, URLs, text) into **structured, image-enriched learning material**, with optional **Moodle LMS publishing**.

It is designed for **research labs, edtech teams, and automation-first content pipelines**.

---

## ✨ Key Features

- 📄 Extracts and chunks content from documents or sources
- 🧠 Reduces and summarizes using LLM workflows
- 🧱 Converts content into structured topics (HTML / Markdown-ready)
- 🖼️ Generates realistic AI images (SD / SDXL / Flux)
- 🎓 Publishes directly to Moodle via Web Services
- 🔁 Fully scriptable end-to-end pipeline

---

## 🧠 High-Level Architecture

```
Input (PDF / URL / Text)
        ↓
[Phase 1] Extract & Chunk
        ↓
[Phase 2] Reduce / Summarize
        ↓
[Phase 3] Topic & Narrative Generation
        ↓
[Phase 4] AI Image Injection
        ↓
[Phase 5] Moodle LMS Upload (Optional)
```

---

## 📁 Project Structure

```
repo-root/
├── src/                  # Core AI generation pipeline
│   ├── phase1_extract_chunk.py
│   ├── phase2_reduce.py
│   ├── phase2_summarize_chunks.py
│   ├── agent_generate_topics_html.py
│   ├── agent_narrativize_topics.py
│   ├── agent_image_injector_local.py
│   ├── agent_image_injector.py
│   ├── agent_e_moodle_importer_pages_fixed.py
│   ├── load_*_models.py
│   ├── utils_io.py
│   └── run_script_in_pipe.sh
│
├── moodle_core/           # ⚠️ Moodle core patches (manual apply)
│   └── moodle/
│       ├── lib/
│       │   ├── filelib.php        # patched
│       │   └── filelib_orig.php   # original backup
│       └── mod/page/
│           ├── lib.php            # patched
│           └── lib_orig.php       # original backup
│
├── web_service/           # Moodle local web service plugin
│   └── local/vgenws/
│       ├── db/services.php
│       ├── externallib.php
│       ├── lib.php
│       ├── version.php
│       └── lang/en/local_vgenws.php
│
└── debug/                # Internal testing & legacy scripts
```

```
src/
├── phase1_extract_chunk.py
├── phase2_reduce.py
├── phase2_summarize_chunks.py
├── agent_generate_topics_html.py
├── agent_narrativize_topics.py
├── agent_image_injector_local.py
├── agent_image_injector.py
├── agent_e_moodle_importer_pages_fixed.py
├── load_*_models.py
├── utils_io.py
├── run_script_in_pipe.sh
└── debug/   # internal testing & legacy scripts
```

---

## ⚙️ Requirements

- Python **3.9+**
- Linux (Ubuntu recommended)
- CUDA (optional, for GPU image generation)
- Moodle LMS (optional)

Typical dependencies include:
- transformers
- diffusers
- torch
- beautifulsoup4
- requests

> 📌 A full `requirements.txt` can be generated from the active environment.

---

## ▶️ Usage

### Run Full Pipeline

```bash
bash run_script_in_pipe.sh <input_source>
```

Example:
```bash
bash run_script_in_pipe.sh data/sample.pdf
```

---

## 🔹 Phase-by-Phase Execution

### Phase 1 — Extract & Chunk
```bash
python phase1_extract_chunk.py <input_source>
```

### Phase 2 — Reduce / Summarize
```bash
python phase2_reduce.py
```

### Phase 3 — Generate Topics
```bash
python agent_generate_topics_html.py
```

### Phase 4 — Inject AI Images
```bash
python agent_image_injector_local.py
```

### Phase 5 — Upload to Moodle (Optional)
```bash
python agent_e_moodle_importer_pages_fixed.py \
  --index outputs/topic_pages/index.json \
  --pagedir outputs/topic_pages \
  --moodle-url <URL> \
  --token <TOKEN> \
  --course-fullname "Course Name" \
  --course-shortname "COURSE101"
```

---

## 🧪 Debug & Development

The `debug/` directory contains:
- Legacy Moodle importers
- Web service experiments
- Regression and sandbox tests

These scripts are **not part of the production pipeline**.

---

## 🧩 Moodle Integration (Advanced)

VGen integrates with Moodle at **two levels**:

### 1️⃣ Moodle Core Patches (Optional but Powerful)

Located in `moodle_core/`, these patches modify Moodle core behavior to better support **automated page creation and file handling**.

**Patched areas:**
- `lib/filelib.php`
- `mod/page/lib.php`

Each patched file includes an `_orig.php` backup for traceability.

> ⚠️ These patches must be applied **manually** and are intended for **controlled/self-hosted Moodle deployments**.

---

### 2️⃣ Moodle Web Service Plugin (`local_vgenws`)

Located in `web_service/local/vgenws`, this plugin exposes **custom web service endpoints** used by the VGen pipeline.

**Responsibilities:**
- Programmatic page creation
- File attachment and embedding
- Structured content import

**Key files:**
- `externallib.php` — Web service definitions
- `db/services.php` — Service registration
- `lib.php` — Plugin hooks

Install by copying `local/vgenws` into your Moodle `local/` directory and completing the standard plugin installation.

---

## 🗺️ Roadmap

- [ ] Markdown (`.md`) topic generator
- [ ] Unified CLI (`vgen build ...`)
- [ ] Plugin-based agent registry
- [ ] Vector DB support (FAISS / Chroma)
- [ ] Dockerized deployment

---

## 🤝 Contributing

Contributions are welcome.

1. Fork the repo
2. Create a feature branch
3. Commit with clear messages
4. Open a Pull Request

---

## 📜 License

This project is released under the **MIT License**.

---

## 🧠 Philosophy

> *"Good automation does not replace educators — it amplifies them."*

VGen is built to keep **humans in control**, with AI as a **scalable collaborator**.

---

## ⭐ Acknowledgements

- Open-source LLM & Diffusion communities
- Moodle Web Services API
- Educators pushing automation forward

