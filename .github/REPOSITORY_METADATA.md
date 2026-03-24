# GitHub repository: description & topics

Copy these into **Settings → General** on GitHub: **Description**, **Website** (optional), and **Topics**.

## Short description (English) — About box

```
Python bot for VFS Global appointment checks: Playwright automation, optional GoLogin GPM, multi-window runs, Telegram/Email/Twilio alerts. DE / IT / PT destinations.
```

Shorter variant (~160 chars):

```
VFS Global appointment checker: Python, Playwright, optional GPM, multi-window, Telegram/Email/Twilio. Supports DE, IT, PT.
```

## وصف قصير (عربي) — يمكن وضعه في README أو الوصف إن دعم المنصة

```
بوت Python للتحقق من مواعيد VFS Global: أتمتة Playwright، دعم اختياري لـ GPM (GoLogin)، نوافذ متوازية، إشعارات Telegram/البريد/Twilio. وجهات: ألمانيا، إيطاليا، البرتغال.
```

## Suggested Topics (GitHub)

Add as **Topics** (tags) on the repository — pick what fits; GitHub allows up to 20 topics.

| Topic | Why |
|-------|-----|
| `python` | Language |
| `playwright` | Browser automation |
| `selenium` | GPM / profile tooling |
| `automation` | General |
| `vfs-global` | Product context |
| `appointment-booking` | Use case |
| `gologin` | GPM ecosystem |
| `browser-automation` | Category |
| `telegram-bot` | Notifications |
| `twilio` | Notifications |
| `smtp` | Email notifications |
| `multi-threading` | Parallel windows |
| `configparser` | Config style |
| `open-source` | License posture |

**One-line copy-paste (space-separated for GitHub UI):**

```
python playwright selenium automation vfs-global appointment-booking gologin browser-automation telegram-bot notifications open-source
```

## Optional website URL

If you publish docs only on GitHub, point **Website** to the main README or a language-specific guide:

```
https://github.com/code-root/vfs-appointment-bot#readme
```

- English documentation file: `https://github.com/code-root/vfs-appointment-bot/blob/main/docs/README_EN.md`
- التوثيق العربي: `https://github.com/code-root/vfs-appointment-bot/blob/main/docs/README_AR.md`

## Related: CI workflow

See `.github/workflows/ci.yml` — push to `main` / `master` runs Python compile + import smoke checks.
