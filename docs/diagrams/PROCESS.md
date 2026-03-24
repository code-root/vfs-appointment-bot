# مخططات العملية — من الإعداد إلى الحجز / Process diagrams (login → booking)

[← README الرئيسي (إنجليزي)](../../README.md) · [← التوثيق العربي](../README_AR.md) · [English summary below](#english-summary) · [صورة SVG](vfs-journey-overview.svg)

تُعرض مخططات **Mermaid** تلقائياً على GitHub عند عرض هذا الملف. المسار الفعلي قد يختلف قليلاً حسب **البلد** (DE / IT / PT) وتغيّرات موقع VFS.

### صورة توضيحية (SVG)

![رحلة البوت من الإعداد إلى الحجز — مخطط مفاهيمي](vfs-journey-overview.svg)

---

## 1) نظرة عامة على المشروع (مكوّنات)

```mermaid
flowchart LR
  subgraph Config["الإعدادات config/*.ini"]
    C1[vfs-credential]
    C2[vfs-url]
    C3[browser / gpm]
    C4[notification]
  end

  subgraph Runner["التشغيل"]
    R[run_vfs_bot.py / main.py]
  end

  subgraph Core["النواة"]
    F[vfs_bot_factory]
    B[VfsBot + DE/IT/PT]
  end

  subgraph External["خارجي"]
    VFS[(VFS Global)]
    GPM[(GPM API)]
    N[Telegram / Email / Twilio]
  end

  Config --> R
  R --> F
  F --> B
  B -->|Playwright| VFS
  B -.->|اختياري| GPM
  B -->|عند توفر موعد| N
```

---

## 2) مسار تشغيل البوت داخل `VfsBot.run()` (مبسّط)

من تسجيل الدخول حتى التحقق من المواعيد والإشعار (حسب التنفيذ في `vfs_bot/vfs_bot.py`).

```mermaid
flowchart TD
  S([بداية run]) --> L{قراءة الإعدادات}
  L --> U{vfs-url موجود؟}
  U -->|لا| E1[تسجيل خطأ / إنهاء]
  U -->|نعم| P[جمع appointment_params]
  P --> G{GPM مفعّل؟}
  G -->|نعم| GP[اتصال GPM + CDP / سياق متصفح]
  G -->|لا| BR[تشغيل Playwright محلي Chromium/Firefox/WebKit]
  GP --> PG[صفحة جديدة + تموضع النافذة]
  BR --> PG
  PG --> CAP[إعداد امتداد الكابتشا إن وُجد]
  CAP --> NAV[الانتقال إلى رابط VFS]
  NAV --> LOGIN[تسجيل الدخول / تفعيل الحساب إن لزم]
  LOGIN -->|فشل| E2[LoginError]
  LOGIN -->|نجاح| WIZ[مسار الموعد: مركز / فئة / تقويم]
  WIZ --> CHK{مواعيد متاحة؟}
  CHK -->|نعم| NF[إشعارات + إرجاع True]
  CHK -->|لا| LOOP{وضع فحص مستمر؟}
  LOOP -->|نعم| WAIT[انتظار check_interval]
  WAIT --> WIZ
  LOOP -->|لا| RET[إرجاع False / إعادة محاولة حسب runner]
  NF --> END([إغلاق المتصفح / إيقاف GPM])
  RET --> END
  E1 --> END
  E2 --> END
```

---

## 3) `run_vfs_bot.py`: نوافذ متوازية

```mermaid
flowchart TD
  M([main]) --> V[التحقق من الإعدادات]
  V --> T{عدد النوافذ N}
  T --> W1[Thread 1: vfs_bot.run]
  T --> W2[Thread 2: vfs_bot.run]
  T --> W3[Thread N: ...]
  W1 --> EV{appointment_found?}
  W2 --> EV
  W3 --> EV
  EV -->|أي نافذة True| STOP[إشارة إيقاف للبقية]
  EV -->|لا| W1
  STOP --> X([انتهاء])
```

---

## 4) اختيار البلد (Factory)

```mermaid
flowchart LR
  A[source + destination codes] --> F{destination}
  F -->|DE| DE[VfsBotDe]
  F -->|IT| IT[VfsBotIt]
  F -->|PT| PT[VfsBotPt]
  F -->|أخرى| ERR[UnsupportedCountryError]
```

---

## 5) تدفق الإشعارات

```mermaid
flowchart LR
  EV[حدث: موعد متاح] --> CF[notification_client_factory]
  CF --> TG[Telegram]
  CF --> EM[Email]
  CF --> TW[Twilio]
```

---

## English summary

1. **Components:** `config/*.ini` feeds `run_vfs_bot.py` / `main.py` → `vfs_bot_factory` picks **DE / IT / PT** bot → **Playwright** drives **VFS Global**; optional **GPM**; **notifications** on success.  
2. **Core run:** Load URL & params → **GPM or local browser** → open **VFS** → **login** → **appointment wizard** (center, category, calendar) → **slot check** → if slots: **notify** and return; else **wait/retry** (continuous mode or outer loop).  
3. **Multi-window:** several threads run `vfs_bot.run` until one sets **appointment found**.  
4. **Factory:** destination code maps to `VfsBotDe` / `VfsBotIt` / `VfsBotPt`.

**Illustrative image (SVG):** open [vfs-journey-overview.svg](vfs-journey-overview.svg) in the browser or GitHub for a single-page visual of the same journey.

---

*الرسوم التوضيحية تشرح التصميم المنطقي؛ واجهة VFS قد تتغير مع الوقت.*
