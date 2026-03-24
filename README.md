# VFS Appointment Bot · بوت مواعيد VFS

**English:** Automates checks on **VFS Global** appointment flows (DE / IT / PT) with optional **GPM**, **Playwright**, multi-window runs, and **Telegram / Email / Twilio** alerts.

**العربية:** أتمتة التحقق من مواعيد **VFS Global** (ألمانيا / إيطاليا / البرتغال) مع **GPM** و**Playwright** اختياريين، نوافذ متوازية، وإشعارات **Telegram / البريد / Twilio**.

---

## Documentation / التوثيق

| Language | Guide |
|----------|--------|
| **English** | **[docs/README_EN.md](docs/README_EN.md)** — full documentation, setup, layout, support |
| **العربية** | **[docs/README_AR.md](docs/README_AR.md)** — الشرح الكامل بالعربية |

**Repository:** [github.com/code-root/vfs-appointment-bot](https://github.com/code-root/vfs-appointment-bot)

### Quick links

| Topic | English | العربية |
|--------|---------|---------|
| Run & install | [docs/README_RUN.md](docs/README_RUN.md) | نفس الملف (عربي داخل المستند) |
| GPM | [docs/README_GPM.md](docs/README_GPM.md) | نفس الملف |
| GitHub push | [docs/GITHUB.md](docs/GITHUB.md) | نفس الملف |
| Repo metadata & CI | [.github/REPOSITORY_METADATA.md](.github/REPOSITORY_METADATA.md) | وصف ووسوم مقترحة + إنجليزي |
| **مخططات العملية** | [docs/diagrams/PROCESS.md](docs/diagrams/PROCESS.md) (Mermaid) | [صورة SVG](docs/diagrams/vfs-journey-overview.svg) — من الإعداد إلى الحجز |

```bash
git clone https://github.com/code-root/vfs-appointment-bot.git
cd vfs-appointment-bot
pip install -r requirements.txt
playwright install chromium
python run_vfs_bot.py
```

*(Configure `config/` first — see the language-specific guides above.)*
