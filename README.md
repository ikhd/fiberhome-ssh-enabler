<div align="center">

# FiberHome SSH Enabler

**تفعيل SSH على راوترات FiberHome بطريقة آمنة وموثوقة — من Windows و macOS**

*Securely and reliably enable SSH on FiberHome routers — from Windows & macOS*

[![Version](https://img.shields.io/badge/version-2.0.0-blue.svg)](https://github.com/ikhd/fiberhome-ssh-enabler/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/ikhd/fiberhome-ssh-enabler/blob/master/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.8+-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS-0078D6)](#-التثبيت)
[![Made for Routers.World](https://img.shields.io/badge/Made%20for-Routers.World-success)](https://routers.world)

[العربية](#-المميزات) • [English](#-features) • [التثبيت](#-التثبيت) • [الإعدادات](#-الإعدادات)

</div>

---

## ✨ المميزات

- 🔓 **تفعيل SSH آلي** — بدون telnet أو تدخّل يدوي معقّد
- 🔑 **كلمة مرور عشوائية آمنة** — مشفّرة بـ MD5-crypt وتُحفظ محلياً
- 🔁 **استمرارية اختيارية بعد إعادة التشغيل** — عبر `--persist`
- 🔄 **تغيير أو إعادة توليد كلمة مرور SSH** — عبر `--change-password` و `--regenerate-password`
- 💻 **يدعم Windows و macOS** — نفس السكريبت على النظامين
- 📡 **طريقتان للتسليم** — HTTP server (الأسرع) و inline payload (احتياطي)
- 🔍 **كشف الـ LAN تلقائياً** — والتحقق من الاتصال قبل البدء
- ♻️ **استعادة إعدادات SMS** — يرجّع الإعداد الأصلي بعد التفعيل
- 🛡️ **معالجة أخطاء ذكية** — إعادة المحاولة تلقائياً عند الفشل
- 🔒 **محلي 100%** — لا يتصل بأي خادم خارجي

## ⚙️ المتطلبات

| العنصر | المتطلب |
| ------ | ------- |
| نظام التشغيل | Windows 10+ أو macOS 10.13+ |
| Python | الإصدار 3.8 أو أحدث |
| المكتبات | `requests` |
| الاتصال | LAN أو Wi-Fi مع الراوتر |
| الراوتر | FiberHome 5G CPE Pro أو طراز مشابه |

## 🚀 التثبيت

> المتطلب الوحيد هو **Python 3.8+** ومكتبة `requests`.

### الطريقة الأولى: عبر Git (موصى بها)

```bash
git clone https://github.com/ikhd/fiberhome-ssh-enabler.git
cd fiberhome-ssh-enabler

# Windows
pip install requests

# macOS / Linux
pip3 install requests
```

### الطريقة الثانية: تحميل ZIP

نزّل آخر إصدار من [Releases](https://github.com/ikhd/fiberhome-ssh-enabler/releases)، فك الضغط، ثم ثبّت `requests` كما في الأعلى.

> للتأكد من إصدار Python: `python --version` على Windows أو `python3 --version` على macOS.

## 💻 الاستخدام

شغّل السكريبت حسب نظام التشغيل، وسيتصل بالراوتر تلقائياً:

```bash
# Windows (Command Prompt أو PowerShell)
python enable_router_ssh.py

# macOS / Linux
python3 enable_router_ssh.py
```

### أوامر اختيارية

```bash
# استعادة SSH تلقائياً بعد إعادة تشغيل الراوتر
python enable_router_ssh.py --persist

# تغيير كلمة مرور SSH باستخدام إدخال مخفي
python enable_router_ssh.py --change-password

# إنشاء كلمة مرور SSH عشوائية جديدة
python enable_router_ssh.py --regenerate-password
```

يمكن دمج `--persist` مع أحد خياري كلمة المرور، مثلاً:

```bash
python enable_router_ssh.py --persist --change-password
```

### مثال على مخرجات ناجحة

```text
Connecting to router...
Sending SSH enable commands...
Local callback address: 192.168.8.100:8765
  sent inline payload lines 12/15...
  sent inline payload lines 15/15...

SSH is enabled.
Login command: ssh root@192.168.8.1
Password: aB3$cD9@eF2&gH5!jK1
```

### التحقق من التفعيل

```bash
ssh root@192.168.8.1
# أدخل كلمة المرور التي طبعها البرنامج، ثم اكتب exit للخروج
```

## 🔧 الإعدادات

بيانات الاعتماد الافتراضية للراوتر:

| الحقل | القيمة الافتراضية |
| ----- | ----------------- |
| Username | `superadmin` |
| Password | `F1ber$dm` |

إذا كنت تستخدم بيانات مختلفة، أنشئ ملف `credentials.json`:

| النظام | المسار |
| ------ | ------ |
| Windows | `%USERPROFILE%\.fiberguard\credentials.json` |
| macOS / Linux | `~/.fiberguard/credentials.json` |

```json
{
  "username": "superadmin",
  "password": "your_router_password"
}
```

## 🔐 الأمان والخصوصية

- 🔑 **كلمة المرور** تُحفظ في `~/.fiberguard/ssh_password.txt` بصلاحيات محدودة (`600`) بعد نجاح التفعيل
- ♻️ إذا كانت كلمة المرور موجودة مسبقاً، يعيد البرنامج استخدامها
- 🔁 الوضع الافتراضي يبقى مؤقتاً؛ استخدم `--persist` لاستعادة SSH تلقائياً بعد إعادة التشغيل
- 🧩 وضع الاستمرارية يحفظ نسخة `shadow` وسكريبت الاستعادة تحت `/data/fiberhome-ssh/` مع الحفاظ على حسابات النظام الأخرى
- 🛡️ قاعدة SSH في جدار الحماية مقيّدة بواجهة LAN وعنوان الراوتر
- 📩 البرنامج يفعّل SMS مؤقتاً للتواصل مع الراوتر، ثم يستعيد الإعداد الأصلي تلقائياً
- 🔒 **يعمل محلياً فقط** — لا يتصل بأي خادم خارجي، وكلمة المرور لا تُرسل إلا لراوترك الخاص

## 🩺 استكشاف الأخطاء

**❌ Login failed**
بيانات اعتماد الراوتر غير صحيحة. تحقّق من `username` و `password` (الافتراضي `superadmin` / `F1ber$dm`)، أو أنشئ ملف `credentials.json`.

**⚠️ PC and router on different /24 subnets**
جهازك والراوتر ليسا على نفس الشبكة. تأكّد من اتصالك بشبكة الراوتر. يمكن تجاهل التحذير — البرنامج سيحاول طريقة Inline Payload (قد تستغرق وقتاً أطول).

**❌ SSH did not open after timeout**
انقطاع في الاتصال أو مشكلة في SMS gateway. جرّب:

```bash
ping 192.168.8.1        # تأكّد من الاتصال بالراوتر
# ثم أعد تشغيل الراوتر وشغّل البرنامج مجدداً
```

**⚠️ `--persist` لا يعمل على إصدار مختلف من الراوتر**
وضع الاستمرارية يتطلب مساحة `/data` قابلة للكتابة ودعم OpenWrt UCI/firewall include. يبقى الوضع المؤقت الأصلي متاحاً إذا لم يدعم إصدار الراوتر هذه الآلية.

## 🔬 كيف يعمل

1. **الاتصال** — تسجيل الدخول للراوتر
2. **التحضير** — توليد أو قراءة كلمة المرور وإنشاء MD5-crypt hash
3. **الإرسال** — محاولة HTTP، ثم Inline Payload عند الفشل
4. **التفعيل** — تحديث تجزئة `root` فقط في نسخة من ملف `shadow` وتشغيل Dropbear وتحديث الـ firewall
5. **الاستمرارية الاختيارية** — عند استخدام `--persist`، حفظ ملفات الاستعادة تحت `/data` وربطها ببدء جدار الحماية
6. **التحقق** — انتظار الاستجابة على المنفذ 22
7. **الإنهاء** — حفظ كلمة المرور محلياً بعد نجاح التفعيل واستعادة إعدادات SMS

```text
enable_router_ssh.py        # السكريبت الرئيسي
├── api_client.py           # RouterClient — بيانات اعتماد الراوتر
├── router_api.py           # get_advance() / set_sms_enable()
├── shared/auth_store.py    # مخزن بيانات المصادقة
├── HTTP Server             # الطريقة 1 (الأسرع) — تسليم ssh_enable.sh
└── Inline Payload          # الطريقة 2 (الاحتياطية) — إرسال الأوامر مباشرة
```

## ⚠️ إخلاء المسؤولية

هذه الأداة مخصّصة **للاستخدام على راوتر تملكه أنت وعلى شبكتك الخاصة فقط**. تفعيل SSH قد يُبطل ضمان الجهاز أو يخالف شروط مزوّد الخدمة، وأنت وحدك المسؤول عن أي استخدام لها.

---

## ✨ Features

- 🔓 **Automatic SSH enabling** — no telnet or complex manual steps
- 🔑 **Secure random password** — MD5-crypt hashed and stored locally
- 🔁 **Optional reboot persistence** — with `--persist`
- 🔄 **SSH password rotation/regeneration** — with `--change-password` and `--regenerate-password`
- 💻 **Windows & macOS support** — same script on both systems
- 📡 **Two delivery methods** — HTTP server (fast) and inline payload (fallback)
- 🔍 **Automatic LAN detection** — verifies connectivity before starting
- ♻️ **Restores SMS settings** — reverts the original config after enabling
- 🛡️ **Smart error handling** — automatic retry on failure
- 🔒 **100% local** — never connects to any external server

## ⚙️ Requirements

| Item | Requirement |
| ---- | ----------- |
| OS | Windows 10+ or macOS 10.13+ |
| Python | 3.8 or newer |
| Libraries | `requests` |
| Connection | LAN or Wi-Fi with the router |
| Router | FiberHome 5G CPE Pro or similar |

## 🚀 Installation

> The only requirements are **Python 3.8+** and the `requests` library.

### From Git (recommended)

```bash
git clone https://github.com/ikhd/fiberhome-ssh-enabler.git
cd fiberhome-ssh-enabler

# Windows
pip install requests

# macOS / Linux
pip3 install requests
```

### From ZIP

Download the latest release from [Releases](https://github.com/ikhd/fiberhome-ssh-enabler/releases), extract it, then install `requests` as above.

## 💻 Usage

Run the script for your OS — it connects to the router automatically:

```bash
# Windows (Command Prompt or PowerShell)
python enable_router_ssh.py

# macOS / Linux
python3 enable_router_ssh.py
```

### Optional commands

```bash
# Restore SSH automatically after router reboot
python enable_router_ssh.py --persist

# Change the SSH password using hidden input
python enable_router_ssh.py --change-password

# Generate a fresh random SSH password
python enable_router_ssh.py --regenerate-password
```

`--persist` can be combined with either password mode, for example:

```bash
python enable_router_ssh.py --persist --change-password
```

### Example of a successful run

```text
Connecting to router...
Sending SSH enable commands...
Local callback address: 192.168.8.100:8765
  sent inline payload lines 12/15...
  sent inline payload lines 15/15...

SSH is enabled.
Login command: ssh root@192.168.8.1
Password: aB3$cD9@eF2&gH5!jK1
```

### Verify

```bash
ssh root@192.168.8.1
# Enter the printed password, then type exit
```

## 🔧 Configuration

Default router credentials:

| Field | Default |
| ----- | ------- |
| Username | `superadmin` |
| Password | `F1ber$dm` |

If you use different credentials, create a `credentials.json` file:

| OS | Path |
| -- | ---- |
| Windows | `%USERPROFILE%\.fiberguard\credentials.json` |
| macOS / Linux | `~/.fiberguard/credentials.json` |

```json
{
  "username": "superadmin",
  "password": "your_router_password"
}
```

## 🔐 Security & Privacy

- 🔑 The **password** is stored at `~/.fiberguard/ssh_password.txt` with restricted permissions (`600`) after SSH enablement succeeds
- ♻️ If a password already exists, the script reuses it
- 🔁 Default mode remains temporary; use `--persist` to restore SSH automatically after reboot
- 🧩 Persistent mode keeps the shadow copy and restore script under `/data/fiberhome-ssh/` while preserving the router's other shadow entries
- 🛡️ The SSH firewall rule is scoped to the LAN interface and router address
- 📩 The script temporarily enables SMS to talk to the router, then restores the original setting
- 🔒 **Runs entirely locally** — no external servers; your password only ever goes to your own router

## 🩺 Troubleshooting

**❌ Login failed**
Wrong router credentials. Check `username` / `password` (default `superadmin` / `F1ber$dm`), or create a `credentials.json` file.

**⚠️ PC and router on different /24 subnets**
Your PC and router are on different networks. Make sure you're connected to the router. The warning can be ignored — the script will fall back to Inline Payload (may take longer).

**❌ SSH did not open after timeout**
Connection dropped or an SMS gateway issue. Try:

```bash
ping 192.168.8.1        # confirm you can reach the router
# then reboot the router and run the script again
```

**⚠️ `--persist` is unsupported on a firmware variant**
Persistent mode requires writable `/data` storage plus OpenWrt UCI/firewall include support. The original temporary mode remains available when a firmware variant does not provide those facilities.

## 🔬 How it works

1. **Connect** — log in to the router
2. **Prepare** — load or generate the password and build an MD5-crypt hash
3. **Deliver** — try HTTP first, fall back to Inline Payload
4. **Enable** — replace only root's hash in a copy of the existing shadow file, start Dropbear, and update the firewall
5. **Optional persistence** — with `--persist`, store the restore state under `/data` and register a firewall-start hook
6. **Verify** — wait for a response on port 22
7. **Cleanup** — save the local password after successful enablement and restore SMS settings

```text
enable_router_ssh.py        # main script
├── api_client.py           # RouterClient — router credentials
├── router_api.py           # get_advance() / set_sms_enable()
├── shared/auth_store.py    # auth store
├── HTTP Server             # method 1 (fast) — delivers ssh_enable.sh
└── Inline Payload          # method 2 (fallback) — sends commands directly
```

## 🤝 Contributing

Pull requests are welcome! For major changes, please open an issue first to discuss.

1. Fork the project
2. Create your feature branch (`git checkout -b feature/cool-thing`)
3. Commit your changes (`git commit -m 'Add cool thing'`)
4. Push to the branch (`git push origin feature/cool-thing`)
5. Open a Pull Request

When reporting a bug, include your OS, the error message, the steps, and logs if possible.

## 📄 License

[MIT](https://github.com/ikhd/fiberhome-ssh-enabler/blob/master/LICENSE) © Khalid

## ⚠️ Disclaimer

This tool is intended **only for use on a router you own, on your own network**. Enabling SSH may void your device warranty or violate your ISP's terms of service. You are solely responsible for any use of this tool, and the authors are not liable for any damage, data loss, or issues that may result.

---

<div align="center">

**صُنع بـ ❤️ لمجتمع عالم الراوترات**

*Made with ❤️ for the Routers.World community*

</div>
