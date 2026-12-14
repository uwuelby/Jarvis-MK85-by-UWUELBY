# Ultra-Jarvis — yo'l xaritasi (2026-12-15)

Bu hujjat yuborilgan barcha g'oyalarni (asab tizimi, ko'p qurilmali ong, Night-Shift, Vision-to-Action,
3 qavatli xotira, Zero-Trust, kvant/matematika, mobil ilova, OSINT/kontrrazvedka, Ultron/F.R.I.D.A.Y.
modullari, ekspertlar kengashi va h.k.) **haqiqiy kod holati** bilan solishtiradi va bosqichlarga bo'ladi.

Qoida: hech narsa "imkonsiz" emas, lekin har bir modul **o'lchanadigan "tayyor" mezoni** bilan quriladi.
Katalog matni yoki stub "tayyor" hisoblanmaydi.

---

## 0. Arxitektura: "Yengil tana — kuchli bulut miya"

```
 iPhone (PWA + Shortcuts + AirPods)        Server agentlari (TPS/RAM/log, har 5 s)
              \                               /
               \   Tailscale / WireGuard     /
                v                           v
        ┌──────────────────────────────────────────┐
        │  Jarvis Core (VPS, 24/7)                  │
        │  FastAPI + WebSocket gateway  ← Reflex miya│
        │  Redis navbat → Worker swarm (Docker)     │
        │  Xotira: SQLite + vektor (Chroma)         │
        │  Zero-Trust gate (core/autonomy)          │
        └──────────────────────────────────────────┘
                ^
                |  shifrlangan ko'prik
        Uy PK (Windows) — Desktop agent:
        nervous/ (datchiklar) + jarvis_desktop (HUD, ovoz) + lokal Ollama
```

Asosiy tamoyillar:
1. **Mikro-yadro + plaginlar.** Yangi qobiliyat = yangi plagin, `main_classic.py`ga qo'shimcha emas.
2. **Bitta ruxsat tizimi.** Har qanday harakat `core/autonomy/gate.py` orqali o'tadi
   (Tier 0 = yashil/avtonom … Tier 2–3 = qizil, ovozli "Tasdiqlayman" bilan).
3. **8 GB RAM byudjeti.** Desktop yadrosi < 200 MB; og'ir ishlar — VPS, IBM Quantum yoki RTX 4050 (CuPy).
4. **Proaktivlik voqealardan.** Datchik → `NervousBus` → persona → ovoz/Telegram/HUD.

---

## 1. Holat jadvali (inventar)

`EXISTS` = ishlaydigan kod, `PARTIAL` = qisman/katalog, `MISSING` = yo'q.

| # | Qobiliyat | Holat | Asosiy fayllar |
|---|---|---|---|
| 1 | Asab tizimi: RAM/CPU/disk/batareya, server, clipboard datchiklari | **YANGI (shu bosqich)** | `nervous/` |
| 2 | Ko'p qurilmali ko'prik (Telegram/WS/VPS/PWA) | PARTIAL | `jarvis_telegram.py`, `remote_control.py`; `web_pwa/` bo'sh |
| 3 | Night-Shift dev agent (branch → test → ertalabki hisobot) | PARTIAL | `actions/dev_agent.py`, `actions/sleep_handoff.py` |
| 4 | Ekran/Vision, Playwright, Windows UI | EXISTS | `actions/browser_control.py`, `actions/screen_processor.py`, `vision/` |
| 5 | 3 qavatli xotira, vektor qidiruv | EXISTS (graf yo'q) | `memory/memory_layers.py`, `core/hybrid_memory.py` |
| 6 | Persona / kayfiyat / "aqlli tanqidchi" | Persona bor, tanqidchi yo'q | `core/persona/engine.py`, `nervous/persona.py` |
| 7 | Zero-Trust zonalar, ovozli tasdiq | EXISTS | `core/autonomy/{gate,policy,voice_auth,shadow_mode}.py` |
| 8 | Mikro-yadro, yagona event bus | PARTIAL | `actions/plugin_host.py`, `nervous/bus.py`, `jarvis_desktop/event_bus.py` |
| 9 | Kvant (Qiskit/PennyLane), SymPy, o'z-o'zini tekshiruvchi matematika | MISSING | `actions/quantum_assistant.py` (stub) |
| 10 | Agent Factory, Docker sandbox | EXISTS | `agent_factory/`, `jarvis_app/services/sandbox.py` |
| 11 | Agentlar to'dasi / ekspertlar kengashi / Red-team | PARTIAL | `actions/multi_agent_orchestrator.py` |
| 12 | Monte-Karlo / genetik / Optuna | PARTIAL | faqat javob tanlash sampleri |
| 13 | Revers-injiniring (Ghidra/radare2/tshark) | PARTIAL | `actions/kali_suite.py` (katalog) |
| 14 | Mobil ilova (pult, qizil trevoga, skaner, fikrlar seyfi) | MISSING | — |
| 15 | Serverlar floti, self-healing | PARTIAL | `nervous/sensors/server.py`, `core/self_healing_engine.py` |
| 16 | Moliya, donat analitikasi | PARTIAL | `actions/finance_analysis.py`, `actions/income_dashboard.py` |
| 17 | Kontent zavodi (FFmpeg, subtitr, trend) | PARTIAL | `marketing/` |
| 18 | LifeOS (jadval, sport, uyqu, SRS) | PARTIAL | `core/health/`, `actions/reminder.py` |
| 19 | GPS / geo-triggerlar | MISSING | — |
| 20 | Ovozdan emotsiya | PARTIAL (scaffold) | `memory/voice_sentiment.py` |
| 21 | OSINT (crt.sh, Shodan, EXIF, graf) | PARTIAL (katalog) | `actions/osint_suite.py`, `core/osint_telegram*.py` |
| 22 | Kontrrazvedka (canary, honeypot, leak, typosquat) | PARTIAL (katalog) | `actions/osint_suite.py` |
| 23 | Qo'l jestlari, golografik HUD | EXISTS | `actions/hand_gesture_control.py`, `actions/holodesk_3d.py` |
| 24 | Voiceprint / Mehmon rejimi | Voiceprint bor, mehmon rejimi yo'q | `core/autonomy/voice_auth.py` |
| 25 | Nomlangan protokollar (Brifing, Bunker, Toza varaq) | PARTIAL | `actions/morning_briefing.py` |
| 26 | Backup / DR / SHA-256 yaxlitlik | PARTIAL | `actions/horizon_audit_chain.py` |
| 27 | Kali ko'prigi, o'z infratuzilmasini audit | EXISTS | `core/kali_bridge.py`, `security/authorization_gate.py` |
| 28 | Aqlli xona (ESP32/MQTT, CO₂) | PARTIAL | `actions/mqtt_orchestrator.py` |
| 29 | Ovozli xabar distilleri | PARTIAL | `jarvis_telegram.py` |
| 30 | Buyurtma ovchisi / daromad | EXISTS | `actions/kwork_*`, `marketplace/` |
| 31 | Oflayn qalqon / Ollama | PARTIAL | `actions/mk85_model_router.py` |
| 32 | Multi-Brain router | EXISTS | `actions/mk85_model_router.py` |

**Eng katta bo'shliqlar:** mobil ilova + VPS gateway, kvant/SymPy, Night-Shift sikli, GPS,
haqiqiy OSINT/kontrrazvedka kodi, Optuna/simulyatsiya, ekspertlar kengashi, yagona mikro-yadro.

---

## 2. Bosqichlar

Har bosqich 1–2 hafta. Har biri oldingisiga tayanadi.

### Bosqich 1 — Asab tizimi ✅ (shu commitda)
- `nervous/bus.py` — pub/sub, cooldown, eskalatsiya.
- Datchiklar: RAM ≥ 85 % / CPU / disk / batareya, server HTTP/TCP + TPS, clipboard Traceback, tungi 2–5 "aqlli tormoz", 2 soatlik fokus.
- Har bir "tuzatish" faqat **taklif**, `core/autonomy/gate.py` orqali tasdiqlanadi.
- Ishga tushirish: `start_nervous.bat` yoki `python -m nervous`.
- **Keyingi qadam:** `jarvis_desktop` ichida avtomatik ishga tushirish va HUDga chiqarish.

### Bosqich 2 — Markaziy miya (VPS) + mobil MVP
- `gateway/` — FastAPI + WebSocket, token auth, Tailscale ichida.
- `nervous` voqealarini gateway'ga uzatuvchi `RemoteSink`.
- `web_pwa/` — Dark Crimson/Obsidian HUD: mikrofon tugmasi, 4 ta tezkor pult tugmasi
  ("Serverlar holati", "Wake-on-LAN", "Anti-DDoS", "Bugungi hisobot"), Qizil trevoga push.
- iOS Shortcuts → "Jarvis" → gateway `/voice`.
- Tayyor mezoni: telefondan "serverlar holati" → 3 s ichida javob.

### Bosqich 3 — Night-Shift va "Uyga borguncha tayyor"
- Redis navbat + worker; vazifa → `git worktree` / alohida branch → Docker'da test → Red-team tanqid → `reports/morning_YYYY-MM-DD.md`.
- Geofence (Bosqich 6) yoki qo'lda "uydaman" → `git pull` + Wake-on-LAN.
- Asosiy branchga hech qachon avtomatik merge yo'q (Tier 2).

### Bosqich 4 — Hisob-kitob yadrosi (matematika va kvant)
- `compute/math_prover.py` — SymPy: yechish → orqaga qo'yib tekshirish → faqat tasdiqlangan javob ovozga.
- `compute/quantum.py` — Qiskit Aer lokal simulyator; IBM Quantum token bo'lsa — bulut. Bloch sferasi Plotly'da.
- `compute/optimize.py` — Optuna + genetik qidiruv, "Simulyatsiya matritsasi" jonli grafigi.
- `compute/montecarlo.py` — 100 000 ssenariy, NumPy vektorlashgan; CuPy bo'lsa RTX 4050da.
- O'yin iqtisodi uchun agent-based simulyator (treyder/yangi o'yinchi/buzuvchi populyatsiyalari, 30 kun).

### Bosqich 5 — Ekspertlar kengashi va o'z-o'zini rivojlantirish
- `council/` — 4 rol (kiberauditor, biznes-strateg, minimalist dasturchi, ehtiyotkor moliyachi) + sintezator.
- "Kapalak effekti" daraxti (1 oy / 6 oy / 2 yil, ehtimollar bilan).
- Xatolar muzeyi: har muvaffaqiyatsiz skript → `runtime/postmortem.sqlite` → keyingi promptga qoida.
- Mantiqiy xato / manipulyatsiya skaneri (matn uchun).
- Kod arxeologi: `git log` churn × murakkablik (radon) → texnik qarz radari.

### Bosqich 6 — Mobil sezgilar va LifeOS
- GPS (PWA Geolocation / Shortcuts) → geo-triggerlar: universitet, do'kon, uyga 500 m.
- Fikrlar seyfi: ovoz → Whisper → tuzilgan To-Do loyiha papkasiga.
- Mobil Vision: kamera → masala/ekran xatosi tahlili.
- Interval takrorlash, dars jadvali, sport setlari, suv, uyqu.

### Bosqich 7 — Kiberqalqon (faqat o'z infratuzilmang)
- Leak radar: o'z domen/email/kalitlaring uchun GitHub code search + HIBP API.
- Typosquat radari: o'z brending (`netherrise.uz` kabi) uchun dnstwist + CertStream.
- Canary tokenlar o'z papkalaring va serverlaringda.
- Honeypot portlar o'z VPS'ingda → IP/ASN log → fail2ban/nftables taklifi (Tier 2).
- Passiv recon (crt.sh, DNS, Shodan) — **faqat o'z yoki yozma ruxsat berilgan** domenlar; Kali ko'prigi `security/authorization_gate.py` scope'i bilan.
- Fayl kriminalistikasi: EXIF/XMP, PDF metama'lumotlari — o'zingga yuborilgan fayllar uchun.
- Evil-Twin Wi-Fi ogohlantirishi, BLE "sen bilan birga yurgan noma'lum trekker" detektori (himoya maqsadida).

### Bosqich 8 — Uzluksizlik va xavfsizlik protokollari
- Gibrid oflayn qalqon: bulut API yo'q → Ollama, lokal buyruqlar.
- Restic shifrlangan tungi backup + tiklash testi + SHA-256 yaxlitlik.
- Nomlangan protokollar: Tonggi brifing, Bunker, Toza varaq, Qora quti (oxirgi 5 daqiqa loglari arxivi).
- Mehmon rejimi: voiceprint mos kelmasa — shaxsiy funksiyalar qulf.
- Dead-man's switch (faqat shifrlash + ishonchli kontaktga ogohlantirish; ma'lumotni o'chirmaydi).

---

### Bosqich 9 — Google Workspace (Calendar, Gmail, Contacts, Drive, Tasks)
- `plugins/google_workspace/` — yagona OAuth, `workspace_watcher` (`nervous` datchigi, 4 daqiqada bir marta).
- Avtonom zona: o'qish, saralash, bo'sh vaqtni tekshirish, qoralama, Drive qidiruvi.
- Tasdiq zonasi (Tier 2): email yuborish, taklifnoma, tadbirni o'chirish.
- Xat matni har doim "faqat ma'lumot" sifatida o'raladi (prompt-injection himoyasi).
- Zanjirlar: xat → sana → bo'sh vaqt → tadbir; chek → xarajat jadvali → Drive; tonggi brifing.

### Bosqich 10 — Ko'rish markazi va akustik darvoza
- **Akustik darvoza:** OpenWakeWord ("Jarvis") → voiceprint (`core/autonomy/voice_auth.py`) → buyruq.
  Wake-word bo'lmagan audio qurilmadan chiqmaydi. Istisno: tutun yoki yong'in signali.
- **Ko'p kamerali ko'rish:** noutbuk, iPhone va RTSP IP-kameralar → YOLO + VLM → semantik voqealar `NervousBus`ga.
- **Jismoniy diff:** xonaning "normal" holati; sen yo'qligingda noutbukka yaqinlashish yoki eshik ochilishi → ogohlantirish.
- **"Buyum qayerda?"** — har 5 soniyada obyektlar matnli indeksi (video saqlanmaydi), shifrlangan.
- **Sketch-to-System:** daftar chizmasi → kod, sxema yoki grafik.
- **Ko'z charchog'i telemetriyasi:** pirpirash chastotasi, qomat → tanaffus, iliq yorug'lik.
- **Xavfsizlik refleksi:** tutun, uchqun, suv, yiqilish → ESP32 rozetkani uzish + signal + yaqinlarga GPS.
- **Ekran maxfiylik qalqoni:** orqangdan kimdir yaqinlashsa → ekranni xiralashtirish.
- **Stol HUD proyeksiyasi:** proyektor + barmoq kuzatuvi (`actions/hand_gesture_control.py` asosida).
- **Post-kvant seyf:** liboqs (Kyber/Dilithium) + age gibrid shifrlash.
- **Kvant qatlami:** Qiskit/PennyLane/IBM Quantum (Bosqich 4 bilan birga).
- Suhbatdoshning yashirin "mikromimika radari" faqat ochiq rozilik bilan quriladi (masalan, o'z nutq mashqing
  yoki rozilik berilgan intervyu tahlili). Odamlarni yashirincha yolg'on detektoridan o'tkazish qurilmaydi.

### Bosqich 11 — Alohida yoziladigan 9 ta aniq modul

| Modul | Fayl (reja) | Asosiy vosita | Zona |
|---|---|---|---|
| Instant Device Bridge (umumiy bufer + fayl teleporti) | `plugins/device_bridge/` | Tailscale + FastAPI + pyperclip, faqat token bilan | Tier 1 |
| Zero-Touch Credential Vault | `plugins/vault/` (mavjud crypto vault asosida) | age/cryptography, PyOTP; `.env`ga yozish tasdiq bilan, sir hech qachon chatda chiqmaydi | Tier 2 |
| Anti-Theft Trap + Subscription Guard | `plugins/guardian/` | Windows hodisa jurnali (4625), o'z qurilmangda old kamera surati; obuna sanalari kalendardan | Tier 1 |
| Ad & Influencer ROI Tracker | `plugins/roi/` | promokod/UTM → daromad jadvali, SQLite | Tier 0 |
| Zero-Panic Disaster Recovery | `plugins/backup/` | Restic + Rclone, tungi tiklash testi | Tier 1, tiklash Tier 2 |
| Zero-Noise Digester + Document Builder | `plugins/digest/` | yt-dlp subtitrlari, PyMuPDF, FAISS; python-docx/WeasyPrint | Tier 0 |
| Hardware Acoustic Doctor | `nervous/sensors/acoustic.py` | sounddevice + FFT, ventilyator spektri bazaviy chizig'idan og'ish | Tier 0 |
| Oilaviy g'amxo'rlik + Post-Call parser | `plugins/family_care/` | Calendar/Tasks (Bosqich 9), Whisper | Tier 1 |
| Zero-Effort Progress Ledger | `plugins/ledger/` | `git log`, Tasks, LifeOS jurnali → yakshanba hisoboti | Tier 0 |

Bundan tashqari: Cross-Project Knowledge Harvester (barcha repolar bitta vektor indeksda), Predictive Intent
Pre-Caching, Distributed Mesh Compute Offloader (telefon / RTX VRAM / VPS), Live Social-Engineering Guard
(faqat **seni** bosim va firibgarlikdan ogohlantiradi), Self-Healing Environment (konflikt bo'lsa alohida venv/Docker).

### Model marshrutlash (limitlarni tejash)

| Vazifa | Model |
|---|---|
| Kod, refaktoring, testlar, skriptlar | Claude Sonnet |
| Arxitektura, Red-Team audit, yakuniy tekshiruv, og'ir matematika/kvant | Claude Opus |
| AirPods jonli suhbati, tezkor buyruqlar | tezkor ovozli/Flash model |
| Wake-word, voiceprint, oflayn rejim, maxfiy fayllar | lokal (OpenWakeWord, Ollama) |

Mavjud `actions/mk85_model_router.py` shu jadval asosida sozlanadi. Xatosiz konveyer:
Sonnet ijrochi → Docker/SymPy sandbox → Opus Red-Team.

## 3. Chegara qo'yilgan g'oyalar (va nima uchun)

Bular "imkonsiz" emas — lekin xavfsiz shaklda quriladi:

| G'oya | Qanday quriladi |
|---|---|
| Begona shaxs bo'yicha "dosye", faollik vaqt zonasi, psixologik zaiflik portreti | Faqat **o'zing** va **o'z akkauntlaring** uchun ("menda nima ochiq qolgan?"). Uchinchi shaxslarni kuzatish/profillash qurilmaydi. |
| "Raqamli izlarni yashirish", fingerprint almashtirish | VPN/WireGuard ulanishi va o'z kesh/sessiyalaringni tozalash — bor. Tekshiruvdan qochish vositalari yo'q. |
| Jarvisning o'z hamyoni, avtonom to'lovlar, arbitraj savdosi | Narx/kurs **signallari** va hisobotlar — ha. Pul ko'chirish, savdo, to'lov — har doim sening qo'lingda. |
| Sening nomingdan avtonom muzokara/javob | Javob **qoralamalari** tayyorlanadi, yuborishni sen tasdiqlaysan (Tier 2). |
| Kalitlarni avtomatik `.env`ga joylash, 2FA kodlarini olish | Shifrlangan seyf (age) + biometrik tasdiq; Jarvis parolni hech qachon matnda ko'rsatmaydi. |

---

## 4. O'zimdan qo'shimcha g'oyalar (Opus)

1. **Datchik → qaror jurnali ("Nega aytding?")** — har proaktiv xabar ortidagi raqamlar va qoida
   `runtime/nervous/events.jsonl`da; "Jarvis, nega meni to'xtatding?" desang — dalil bilan javob.
2. **Ishonch kalibratori** — har bashorat (masalan "server 2 soatda to'ladi") keyin haqiqat bilan
   solishtiriladi; Jarvis o'z aniqligini % da biladi va past aniqlikdagi turlarda jimroq bo'ladi.
3. **RAM byudjet qo'riqchisi** — har plagin manifestida `max_rss_mb`; oshsa avtomatik o'chiriladi.
   8 GB noutbuk uchun eng muhim himoya.
4. **"Shovqin byudjeti"** — kuniga max N ta proaktiv xabar; ortig'i kechki dayjestga.
   Jarvis bezovta qiluvchi emas, foydali bo'lib qoladi.
5. **Clipboard → yechim → patch** — Traceback nusxalanganda faqat maslahat emas, fayl yo'li
   loyihada topilsa `git diff` ko'rinishida tuzatish taklifi (Tier 1, sen qo'llaysan).
6. **Changelog-ovoz** — Night-Shift tugagach 30 soniyalik ovozli ertalabki hisobot MP3, telefonga.
7. **"Qizil chiziq" testlari** — Zero-Trust darvozasi uchun avtomatik regressiya to'plami:
   har relizda "rm -rf", "pul o'tkaz", "SSH config" buyruqlari bloklanishi tekshiriladi.
8. **Prompt-injection filtri** — veb-sahifa, email, mijoz xabaridan kelgan matn hech qachon
   buyruq sifatida emas, faqat ma'lumot sifatida modelga beriladi; shubhali joylar belgilanadi.
9. **Plaginlar "sog'lik kartasi"** — har plagin uchun: oxirgi ishga tushish, xato soni, RAM, o'rtacha
   javob vaqti — HUDda bitta jadval. Ishlamaydigan 160+ action faylni aniqlash uchun.
10. **"Jarvis o'zini o'zi imtihon qiladi"** — har tunda 50 ta oltin savol/vazifa (kod, matematika, xotira,
    xavfsizlik) to'plami avtomatik ishga tushadi. Natija pasaysa, ertalab: "Ser, kechagi o'zgarishdan keyin
    matematika aniqligim 94 % dan 81 % ga tushdi".
11. **Kontekstual "keyingi qadam" bashorati** — git branch, ochiq oynalar va soatdan kelib chiqib, kerakli
    fayl/terminal/hujjatni sen so'ramasdan tayyorlab qo'yadi (Silent Pre-Computation).
12. **Bir jumlali "Qaror auditi"** — har muhim qarordan oldin Jarvis bitta savol beradi:
    "Bu qaror 6 oydan keyin ham to'g'ri bo'ladimi?". Javoblar saqlanadi, keyin natija bilan solishtiriladi.
13. **Ko'p modelli konsensus kaliti** — muhim javobda 2 ta turli model (bulut + lokal Ollama) mustaqil
    javob beradi. Ular rozi bo'lmasa, Jarvis "ishonchim past" deydi va Red-team agentni chaqiradi.
14. **Jonli "tizim xaritasi"** — barcha qurilma, server, plagin va agentlar bitta grafda (HUD/PWA).
    Qizil tugun = muammo, bosilganda log va tavsiya ochiladi.
15. **Vaqt kapsulasi** — "Buni 3 oydan keyin eslat, shu kontekst bilan" → kontekst snapshot
    (ochiq fayllar, eslatmalar, suhbat) muhrlanadi va o'z vaqtida qaytadi.
16. **Ovozli makro-yozuvchi** — "Jarvis, yozib ol" → ekrandagi harakatlar ketma-ketligi yozib olinadi,
    nomlangan protokolga aylanadi. Keyingi safar bitta so'z bilan takrorlanadi, xavfli qadamlar Tier 2 da.
17. **O'qish tezlatgichi** — universitet PDF'idan avtomatik flashcard + formulalarni SymPy bilan tekshirish +
    yo'lda 1 daqiqalik ovozli savol-javob (spaced repetition).
18. **"Yolg'iz nuqta" qidiruvchi** — barcha loyihalar uchun haftalik: yagona backup'i yo'q joylar,
    muddati tugayotgan SSL/domen, bitta odamga bog'liq kalitlar.
19. **Energiya-aware rejalashtirish** — noutbuk batareyasi, RTX yuklamasi va elektr tarifi bo'yicha
    og'ir hisoblarni (render, simulyatsiya) eng qulay vaqtga avtomatik suradi.

20. **Arxiv tozalovchi** — repo ildizidagi 60+ hisobot `.md`/`.log` fayllarni `docs/archive/`ga
    ko'chirish rejasi (avval ro'yxat, keyin tasdiq bilan).

---

## 5. Ma'lum muammolar (shu tekshiruvda topildi)

- Lokal `.venv` buzilgan bo'lishi mumkin (asosiy interpreterda `Lib/encodings` yo'q bo'lsa).
  `main.py` classic rejimlarda `.venv`ni afzal ko'radi; `start_nervous.bat` esa
  `%LOCALAPPDATA%\Programs\Python\Python313` yoki `python`dan foydalanadi.
- Maxfiy kalit/parol fayllari hech qachon commit qilinmasligi kerak: `.gitignore` + `.env`.
- `pytest` o'rnatilmagan; `nervous` testlari stdlib `unittest` bilan yozilgan.
