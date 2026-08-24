# Changelog

جميع التغييرات الملحوظة في هذا المشروع سيتم توثيقها في هذا الملف.

All notable changes to this project will be documented in this file.

## [Unreleased]

### Added
- 🔁 خيار `--persist` لاستعادة SSH تلقائياً بعد إعادة تشغيل الراوتر
- 🔁 Optional `--persist` mode to restore SSH automatically after router reboot
- 🔑 دعم تغيير كلمة مرور SSH عبر `--change-password`
- 🔑 SSH password rotation with `--change-password`
- 🎲 دعم توليد كلمة مرور SSH عشوائية جديدة عبر `--regenerate-password`
- 🎲 Fresh random SSH password generation with `--regenerate-password`
- 🧪 اختبارات وحدات لمنطق كلمات المرور وملفات التفعيل والاستمرارية
- 🧪 Unit tests for password, payload, and persistence helpers

### Changed
- 🛡️ الحفاظ على محتوى `/etc/shadow` الحالي وتغيير تجزئة المستخدم `root` فقط
- 🛡️ Preserve the router's existing `/etc/shadow` entries and replace only the `root` hash
- 🔒 تقييد قاعدة جدار الحماية الخاصة بـ SSH بواجهة LAN وعنوان الراوتر
- 🔒 Scope the SSH firewall rule to the LAN interface and router address
- 💾 حفظ كلمة مرور SSH محلياً بعد نجاح التفعيل بدلاً من قبل الإرسال
- 💾 Save the local SSH password only after SSH enablement succeeds

## [2.0.0] - 2026-06-06

### Added
- ✨ دعم كامل لـ Windows في المعاينة المباشرة
- ✨ Full Windows support with direct preview
- 📝 تحسين التعامل مع الأخطاء والمحاولة من جديد
- 📝 Improved error handling and automatic retries
- 📖 توثيق شامل لاستكشاف الأخطاء
- 📖 Comprehensive troubleshooting documentation

### Changed
- 🔄 إعادة هيكلة الـ API client للوضوح الأفضل
- 🔄 Refactored API client for better clarity
- 🔧 تحسين معالجة كلمات المرور الآمنة
- 🔧 Enhanced secure password handling

### Fixed
- 🐛 إصلاح مشكلة في الكشف التلقائي للـ LAN
- 🐛 Fixed LAN auto-detection issue
- 🐛 إصلاح مشكلة في استعادة إعدادات SMS
- 🐛 Fixed SMS settings restoration on macOS

## [1.0.0] - 2026-01-15

### Added
- 🎉 الإصدار الأول للمشروع (أساسي لـ macOS)
- 🎉 Initial release with basic macOS support
- 🔓 تفعيل SSH التلقائي
- 🔓 Automatic SSH enabling
- 🔑 توليد كلمة مرور آمنة عشوائية
- 🔑 Secure random password generation
