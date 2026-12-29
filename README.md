# Aura

**A local-first, resource-efficient AI assistant.**

Aura is a personal AI assistant designed to provide capable, versatile artificial intelligence while minimizing dependence on cloud infrastructure, paid APIs, and unnecessary computational resources.

The long-term goal is to build an independent AI environment that can run locally on consumer hardware, coordinate specialized models, manage its own resources, and eventually incorporate custom-developed AI models.

---

## Project Goals

- **Local-first intelligence:** Run AI models locally without requiring paid cloud APIs.
- **Resource efficiency:** Minimize memory, processing, GPU, and energy consumption.
- **Specialized intelligence:** Use different models for different responsibilities rather than relying on one oversized model.
- **Intelligent model routing:** Direct requests to the most appropriate model.
- **Resource management:** Dynamically manage model loading, unloading, and hardware utilization.
- **Persistent memory:** Maintain useful information across conversations.
- **Extensibility:** Support additional models, inference runtimes, and custom-developed AI systems.
- **Standalone application:** Eventually distribute Aura as a Windows executable.

## Hardware Environment

Initial development hardware:

| Component | Specification |
|---|---|
| Operating System | Windows 11 |
| CPU | Intel Core i5-10400F |
| GPU | NVIDIA GTX 1650 Super |
| GPU Memory | 4 GB VRAM |
| System Memory | 32 GB RAM |
| Python | 3.11 (64-bit) |

The architecture will account for hardware limitations and prioritize efficient resource utilization.

## AI Model Architecture

Aura will use specialized local models, each assigned a particular responsibility.

| Responsibility | Model | Status |
|---|---|---|
| General Intelligence | Qwen 3.5 4B | Selected |
| Deep Reasoning | DeepSeek-R1 | Size TBD |
| Standard Coding | Qwen2.5-Coder 3B | Selected |
| Advanced Coding (Turbo) | Qwen3-Coder family | Variant TBD |
| Image Recognition | Gemma 4 E4B | Selected |
| Semantic Memory | EmbeddingGemma 300M | Selected |
| Intent Detection and Routing | Qwen3 1.7B | Selected |

Model selection will consider actual performance, compatibility, memory requirements, inference speed, and energy efficiency.

Model assignments are configurable and may evolve as the project develops.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.11 | Primary development language |
| Ollama | Initial local AI inference runtime |
| Git | Version control |
| PyCharm | Development environment |
| SQLite | Planned local data storage |
| PyInstaller | Potential Windows executable packaging |

Aura's internal architecture will remain independent of its initial inference runtime, allowing alternative runtimes and custom models to be integrated later.

## Project Structure

The project will be organized into independent components with clearly defined responsibilities.

```text
Aura/
├── aura/
│   ├── core/
│   ├── cli/
│   ├── models/
│   ├── services/
│   └── main.py
│
├── tests/
├── data/
├── models/
├── config/
├── requirements.txt
├── .gitignore
└── README.md
```

This structure represents the initial architectural direction and will be expanded as components are formally designed.

## Development Roadmap

### Phase 1 — Foundational Environment
- [ ] Establish the project architecture.
- [ ] Configure the Python environment.
- [ ] Integrate Ollama.
- [ ] Establish a provider-independent inference interface.
- [ ] Implement the initial CLI.
- [ ] Verify local conversations using Qwen 3.5 4B.

### Phase 2 — Model Management
- [ ] Implement a model registry.
- [ ] Implement model loading and unloading.
- [ ] Implement intelligent model routing.
- [ ] Add hardware resource monitoring.
- [ ] Introduce specialized model assignments.

### Phase 3 — Core Intelligence
- [ ] Implement intent detection.
- [ ] Implement persistent memory.
- [ ] Implement semantic retrieval.
- [ ] Introduce multi-model orchestration.
- [ ] Develop the advanced reasoning workflow.

### Phase 4 — Advanced Capabilities
- [ ] Implement coding assistance.
- [ ] Implement Turbo mode.
- [ ] Implement image recognition.
- [ ] Develop custom model integration.
- [ ] Introduce performance and energy benchmarking.

### Phase 5 — User Interface and Distribution
- [ ] Develop a graphical user interface.
- [ ] Implement application settings and configuration.
- [ ] Integrate all major capabilities.
- [ ] Package Aura as a Windows executable.
- [ ] Develop an installation and update process.

## Development Principles

1. **Architecture before implementation:** Define component responsibilities, interfaces, and dependencies before writing implementation code.
2. **Modular development:** Build components independently wherever possible.
3. **Test before integration:** Each component should have its own tests before being integrated into the larger application.
4. **No unnecessary dependencies:** Prefer lightweight, well-maintained libraries.
5. **Local operation:** Core functionality must not depend on paid cloud services.
6. **Resource awareness:** Avoid loading unnecessary models or consuming hardware resources without purpose.
7. **Maintainability:** Favor clear interfaces, documentation, and predictable behavior.

## Current Development Status

Aura is in its initial environment and architecture setup stage.

The first milestone is to establish a working command-line assistant capable of communicating with a locally hosted AI model through Ollama.

**The immediate objective is simple: get Aura running locally, then expand its capabilities without compromising its architectural foundations.**