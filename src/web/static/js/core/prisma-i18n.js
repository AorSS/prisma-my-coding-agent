/**
 * Prisma Frontend Internationalization (i18n) Engine (v264)
 * - 10 built-in world languages (th, en, ja, zh, ko, es, fr, de, vi, ar) + automatic RTL
 * - Full-DOM auto-translation (data-i18n keys + 1,100+ UI/tooltip/dynamic phrases + regex patterns)
 * - Lossless switching (remembers original Thai text so th <-> en <-> ja <-> ar <-> th works seamlessly)
 * - Live MutationObserver (childList + characterData + placeholder/title/aria-label)
 * - Preserves user/AI chat message body text while translating UI chrome (sender labels, buttons, modals, tooltips)
 */
(function (global) {
  'use strict';

  const STORAGE_KEY = 'prisma_locale';
  const RTL_LANGS = new Set(['ar', 'he', 'fa', 'ur']);
  const THAI_RE = /[\u0e00-\u0e7f]/;
  const SKIP_TAGS = new Set(['SCRIPT', 'STYLE', 'CODE', 'PRE', 'TEXTAREA']);
  const SKIP_CONTENT_SEL = '.msg-body, .md, .voice-chat-msg, .session-title, .dock-msg, .ps-trigger-label, .ps-menu';
  const _listeners = new Set();
  const _origTextMap = new WeakMap();
  let _phrasesEn = null;
  let _observer = null;
  let _mutTimer = null;
  let _isApplying = false;

  const REL_TIME_UNITS = {
    en: { s: '$1s ago', m: '$1m ago', h: '$1h ago', d: '$1d ago', w: '$1w ago', mo: '$1mo ago', y: '$1y ago' },
    ja: { s: '$1秒前', m: '$1分前', h: '$1時間前', d: '$1日前', w: '$1週間前', mo: '$1か月前', y: '$1年前' },
    zh: { s: '$1秒前', m: '$1分钟前', h: '$1小时前', d: '$1天前', w: '$1周前', mo: '$1个月前', y: '$1年前' },
    ko: { s: '$1초 전', m: '$1분 전', h: '$1시간 전', d: '$1일 전', w: '$1주 전', mo: '$1개월 전', y: '$1년 전' },
    es: { s: 'hace $1 s', m: 'hace $1 min', h: 'hace $1 h', d: 'hace $1 d', w: 'hace $1 sem', mo: 'hace $1 mes', y: 'hace $1 a' },
    fr: { s: 'il y a $1 s', m: 'il y a $1 min', h: 'il y a $1 h', d: 'il y a $1 j', w: 'il y a $1 sem', mo: 'il y a $1 mois', y: 'il y a $1 an' },
    de: { s: 'vor $1 Sek.', m: 'vor $1 Min.', h: 'vor $1 Std.', d: 'vor $1 T.', w: 'vor $1 Wo.', mo: 'vor $1 Mon.', y: 'vor $1 J.' },
    vi: { s: '$1 giây trước', m: '$1 phút trước', h: '$1 giờ trước', d: '$1 ngày trước', w: '$1 tuần trước', mo: '$1 tháng trước', y: '$1 năm trước' },
    ar: { s: 'منذ $1 ث', m: 'منذ $1 د', h: 'منذ $1 س', d: 'منذ $1 ي', w: 'منذ $1 أسبوع', mo: 'منذ $1 شهر', y: 'منذ $1 سنة' },
  };
  const REL_TIME_RES = [
    [/^(\d+)\s*วิ(?:นาที)?ที่แล้ว$/, 's'],
    [/^(\d+)\s*นาทีที่แล้ว$/, 'm'],
    [/^(\d+)\s*ชม\.?\s*ที่แล้ว$/, 'h'],
    [/^(\d+)\s*ชั่วโมงที่แล้ว$/, 'h'],
    [/^(\d+)\s*วันที่แล้ว$/, 'd'],
    [/^(\d+)\s*สัปดาห์ที่แล้ว$/, 'w'],
    [/^(\d+)\s*เดือนที่แล้ว$/, 'mo'],
    [/^(\d+)\s*ปีที่แล้ว$/, 'y'],
    [/^กำลังแก้ไข:\s*(.+)$/, 'Editing: $1'],
    [/^กำลังทำสำเนาเป็นใบใหม่:\s*(.+)$/, 'Cloning as new preset: $1'],
    [/^ค่ายที่เลือก:\s*(.+)$/, 'Selected Provider: $1'],
  ];

  const DYNAMIC_PATTERNS = [
    // Relative timestamps
    [/^(\d+)\s*วิ(?:นาที)?ที่แล้ว$/, '$1s ago'],
    [/^(\d+)\s*นาทีที่แล้ว$/, '$1m ago'],
    [/^(\d+)\s*ชม\.?\s*ที่แล้ว$/, '$1h ago'],
    [/^(\d+)\s*ชั่วโมงที่แล้ว$/, '$1h ago'],
    [/^(\d+)\s*วันที่แล้ว$/, '$1d ago'],
    [/^(\d+)\s*สัปดาห์ที่แล้ว$/, '$1w ago'],
    [/^(\d+)\s*เดือนที่แล้ว$/, '$1mo ago'],
    [/^(\d+)\s*ปีที่แล้ว$/, '$1y ago'],

    // Cloud Auto-Update & Versions
    [/^เป็นเวอร์ชันล่าสุด\s*\(([^)]+)\)$/, 'Up to date ($1)'],
    [/^ใช้เวอร์ชันล่าสุดอยู่แล้ว\s*\(([^)]+)\)\s*·\s*เช็กล่าสุด\s*(.+)$/, 'Already up to date ($1) · Last checked $2'],
    [/^ใช้เวอร์ชันล่าสุด\s*\(([^)]+)\)\s*อยู่แล้ว$/, 'Already on latest version ($1)'],
    [/^พบเวอร์ชันใหม่\s*([^\s(]+)\s*\(([^)]+)\)\s*จาก\s*(.+)$/, 'New version $1 ($2) available from $3'],
    [/^พบเวอร์ชันใหม่\s*([^\s]+)\s*พร้อมอัปเดตแล้ว!?$/, 'New version $1 ready to update!'],
    [/^พบเวอร์ชันใหม่\s*(.+)$/, 'New version available: $1'],
    [/^\(([^)]+)\)\s*จาก$/, '($1) from'],
    [/^ดาวน์โหลด\s*&\s*อัปเดตเป็น\s*([^\s]+)\s*ทันที$/, 'Download & Update to $1 Now'],
    [/^อัปเดตเป็น\s*([^\s]+)\s*แล้ว\s*\((\d+)\s*ไฟล์\)\s*—\s*กำลังรีสตาร์ท\.{0,3}$/, 'Updated to $1 ($2 files) — restarting...'],
    [/^อัปเดตเป็น\s*([^\s]+)\s*สำเร็จ\s*—\s*กำลังรีสตาร์ท\.{0,3}$/, 'Updated to $1 — restarting...'],
    [/^(@\S+)\s*·\s*(\d+)\s*ข้อความ$/, '$1 · $2 message(s)'],
    [/^(\d+)\s*คีย์$/, (m, n) => `${n} ${Number(n) === 1 ? 'key' : 'keys'}`],
    [/^มีเวอร์ชันใหม่\s*(.+)$/, 'New version $1'],
    [/^ปัจจุบัน\s*(.+)$/, 'Current $1'],
    [/^เช็กล่าสุด\s*(.+)$/, 'Last checked $1'],
    [/^บันทึกไว้แล้ว\s*\(([^)]+)\)\s*—\s*ใส่ใหม่เพื่อเปลี่ยน$/, 'Saved ($1) — enter new to replace'],

    // Voice Mode live status
    [/^(.+?)\s*·\s*ไมค์สดทำงานปกติ\s*\(([^)]+)\)$/, '$1 · Live mic active ($2)'],
    [/^(.+?)\s*·\s*กำลังฟัง\.{0,3}$/, '$1 · Listening...'],
    [/^(.+?)\s*กำลังพูดตอบ\.{0,3}$/, '$1 speaking...'],
    [/^(.+?)\s*·\s*กำลังเชื่อมต่อ\.{0,3}$/, '$1 · Connecting...'],
    [/^(.+?)\s*·\s*พักไมค์อยู่.*$/, '$1 · Mic muted'],
    [/^กำลังฟัง:\s*(.+)$/, 'Listening: $1'],
    [/^บันทึกตั้งค่าเสียง\s*\(([^)]+)\)\s*ของ\s*(@\S+)\s*แล้ว$/, 'Saved voice settings ($1) for $2'],

    // 3D Studio & 3D Map
    [/^ชิ้นส่วน\s*\((\d+)\)$/, 'Parts ($1)'],
    [/^มุม:\s*(.+)$/, 'View: $1'],
    [/^(\d+)\s*โฟลเดอร์\s*·\s*(\d+)\s*ไฟล์$/, '$1 folder(s) · $2 file(s)'],
    [/^(\d+)\s*โฟลเดอร์\s*·\s*คลิกโฟลเดอร์เพื่อเปิดดูทุกไฟล์$/, '$1 folder(s) · Click a folder to view all files'],
    [/^(.+?)\/\s*·\s*(\d+)\s*ไฟล์$/, '$1/ · $2 file(s)'],
    [/^ซิงก์ตามข้อความ\s*#(\d+)\s*\((\d+)\s*ไฟล์\)$/, 'Synced to message #$1 ($2 files)'],
    [/^(.+?)\s*·\s*(\d+)\s*โฟลเดอร์\s*·\s*(\d+)\s*ไฟล์ที่บอทแตะ$/, '$1 · $2 folder(s) · $3 AI-touched'],
    [/^(.+?)\s*·\s*(\d+)\s*โฟลเดอร์$/, '$1 · $2 folder(s)'],
    [/^(\d+)\s*ไฟล์ที่บอทแตะ$/, '$1 AI-touched'],
    [/^(\d+)\s*โฟลเดอร์$/, '$1 folder(s)'],
    [/^(\d+)\s*ไฟล์$/, '$1 file(s)'],

    // Rooms, Profiles, Settings & Status
    [/^กำลังทำงาน\s*(\d+)\s*ห้อง$/, '$1 active room(s)'],
    [/^ตั้งค่ารูปโปรไฟล์ของ\s*(@\S+)$/, 'Avatar Settings for $1'],
    [/^สลับเป็น\s*(@\S+)$/, 'Switch to $1'],
    [/^เปิดห้องแชท\s*(.+)\s*แล้ว$/, 'Opened chat room $1'],
    [/^เปิดแชทป๊อปอัป\s*(@\S+)\s*\(([^)]+)\)$/, 'Open Pop-up Chat $1 ($2)'],
    [/^เปิดแชทป๊อปอัป\s*(@\S+)$/, 'Open Pop-up Chat $1'],
    [/^บันทึกโหมดพัฒนาตัวเอง\s*\(([^)]+)\)\s*เรียบร้อยแล้ว$/, 'Saved self-evolution mode ($1)'],
    [/^Standalone Hub ออนไลน์\s*\(([^)]+)\)$/, 'Standalone Hub Online ($1)'],
    [/^หมวด:\s*(.+)$/, 'Category: $1'],
    [/^สลับธีมเป็น:\s*(.+)$/, 'Switched theme to: $1'],
    [/^อัปเดตไม่สำเร็จ:\s*(.+)$/, 'Update failed: $1'],
    [/^เช็กอัปเดตไม่สำเร็จ:\s*(.+)$/, 'Update check failed: $1'],
    [/^เชื่อมต่อไม่สำเร็จ:\s*(.+)$/, 'Connection failed: $1'],
    [/^เชื่อมต่อสำเร็จ!\s*(.+)$/, 'Connected! $1'],
    [/^โหลด Log ไม่สำเร็จ:\s*(.+)$/, 'Failed to load logs: $1'],
    [/^ดึงรายชื่อโมเดลไม่สำเร็จ:\s*(.+)$/, 'Failed to fetch models: $1'],
    [/^บันทึกภาพ PNG ไม่สำเร็จ:\s*(.+)$/, 'Failed to save PNG: $1'],
    [/^Export 3D ไม่สำเร็จ:\s*(.+)$/, '3D Export failed: $1'],
    [/^Import 3D ไม่สำเร็จ:\s*(.+)$/, '3D Import failed: $1'],
    [/^กำลังทดสอบเชื่อมต่อ Telegram\s*(.+)$/, 'Testing Telegram connection $1'],
    [/^กำลังรีสตาร์ทบอท Telegram\s*(.+)$/, 'Restarting Telegram bot $1'],
    [/^กำลังทดสอบ Route\s*(.+)$/, 'Testing Route $1'],
    [/^อัปเดตสำเร็จ\s*(.*)$/, 'Updated successfully $1'],
    [/^สลับเป็น\s+(@[\w.-]+)$/, 'Switch to $1'],
    [/^กำลังทำงาน\s*(\d+)\s*ห้อง$/, 'Running in $1 room(s)'],
    [/^กำลังทำงาน\s*\((.+?)\)$/, 'Running ($1)'],
    [/^กำลังฟัง:\s*(.+)$/, 'Listening: $1'],
    [/^ยืนยันการลบโปรไฟล์\s+(@[\w.-]+)\?$/, 'Delete profile $1?'],
    [/^เปลี่ยนชื่อโปรไฟล์\s+(@[\w.-]+)\s*เป็น:?$/, 'Rename profile $1 to:'],
    [/^รีเซ็ตการตั้งค่าของ\s+(@[\w.-]+)\s*กลับไปใช้ค่ากลาง Core\?$/, 'Reset $1 settings back to Global Core?'],
    [/^ลบ Config โมเดล\s+(.+?)\s+ออกจาก\s+(@[\w.-]+)\?$/, 'Delete model config $1 from $2?'],
    [/^ลบช่องทางบอท\s+"(.+?)"\s*ใช่ไหม\?$/, 'Delete bot channel "$1"?'],
    [/^ลบ Reverse Proxy Route\s+"(.+?)"\s*ใช่ไหม\?$/, 'Delete Reverse Proxy Route "$1"?'],
    [/^ยืนยันการย้อนไฟล์ทั้งหมดกลับไปยัง Checkpoint\s+(.+?)\?$/, 'Roll back all files to Checkpoint $1?'],
    [/^ต้องการกู้คืนข้อมูลจาก\s+(.+?)\s*ใช่ไหม\?$/, 'Restore backup from $1?'],
    [/^สร้างห้องแชทใหม่สำหรับ\s+(@[\w.-]+)(.*)$/, 'Created new chat room for $1$2'],
    [/^เปิดห้องแชท\s+(.+?)\s+แล้ว$/, 'Opened chat room $1'],
    [/^เปิดห้องแชทเต็มจอของ\s+(@[\w.-]+)$/, 'Opened full-screen chat for $1'],
    [/^บันทึกรูปโปรไฟล์ของ\s+(@[\w.-]+)(.*)$/, 'Saved profile avatar for $1$2'],
    [/^ตั้งค่าเฉพาะโปรไฟล์\s+(@[\w.-]+)$/, 'Profile-specific settings for $1'],
    [/^#\s*ตั้งค่าเฉพาะโปรไฟล์\s+(@[\w.-]+)$/, '# Profile-specific settings for $1'],
    [/^แชทด่วนกับ\s+(@[\w.-]+)(.*)$/, 'Quick chat with $1$2'],
    [/^พิมพ์ข้อความถึง\s+(@[\w.-]+)\.\.\.$/, 'Message $1...'],
    [/^คลิกสลับเป็น\s+(@[\w.-]+)\s*·\s*คลิกขวาเปลี่ยนรูปโปรไฟล์$/, 'Click to switch to $1 · Right-click to change avatar'],
    [/^สร้างห้องกลุ่ม\s+"(.+?)"\s*แล้ว$/, 'Created group room "$1"'],
    [/^เชิญ\s+(@[\w.-]+)\s*เข้าห้องแล้ว$/, 'Invited $1 to room'],
    [/^นำ\s+(@[\w.-]+)\s*ออกจากห้องแล้ว$/, 'Removed $1 from room'],
    [/^นำ\s+(@[\w.-]+)\s*ออกจากห้อง$/, 'Remove $1 from room'],
    [/^โฟลเดอร์ที่บอทสำรวจ:\s*(.+)$/, 'Explored folder: $1'],
    [/^สายหลุด\s*\((\d+)\)\s*·\s*กำลังต่อใหม่อัตโนมัติ\s*\(([^)]+)\)\.\.\.$/, 'Disconnected ($1) · Auto-reconnecting ($2)...'],
    [/^ทดสอบ Route ไม่ผ่าน:\s*(.+)$/, 'Route test failed: $1'],
    [/^ผู้ให้บริการเสียงไม่ใช่ gemini_live\s*(.+)$/, 'Voice provider is not gemini_live $1'],
    [/^⚠️\s*โหลดไฟล์ไม่สำเร็จ:\s*(.+)$/, '⚠️ Failed to load file: $1'],
    [/^Token ซ้ำกับ:\s*(.+)$/, 'Duplicate token with: $1'],
    [/^ดาวน์โหลดไฟล์ 3D Scene\s*\((.+?)\)\s*แล้ว$/, 'Downloaded 3D Scene ($1)'],
    [/^นำเข้าฉาก 3D\s*\((.+?)\)\s*สำเร็จแล้ว$/, 'Imported 3D Scene ($1)'],
    [/^บันทึกรูปเรนเดอร์ 3D\s*\((.+?)\)\s*แล้ว$/, 'Saved 3D render ($1)'],
    // v305: Complete dynamic UI patterns (Onboarding, Bots, Profiles, Cron, Polish, Queue, Vault)
    [/^ขั้นตอน\s*(\d+)\s*\/\s*(\d+)$/, 'Step $1 / $2'],
    [/^ขั้นตอน\s*(\d+)\s*\(ไม่จำกัดรอบ\)$/, 'Step $1 (Unlimited)'],
    [/^(\d+(?:\.\d+)?)\s*วิ$/, '$1s'],
    [/^กำลังคิดและดำเนินการ\s*\(รอบที่\s*(\d+)\)$/, 'Thinking & processing (round $1)'],
    [/^เมื่อวาน\s+(\d{1,2}:\d{2})$/, 'Yesterday $1'],
    [/^ขั้นตอน\s*(\d+(?:\/\d+)?):\s*กำลังคิดและวิเคราะห์$/, 'Step $1: Thinking & analyzing'],
    [/^ขั้นตอน\s*(\d+(?:\/\d+)?):\s*กำลังเรียกใช้เครื่องมือ$/, 'Step $1: Calling tools'],
    [/^ขั้นตอน\s*(\d+(?:\/\d+)?):\s*กำลังประมวลผลผลลัพธ์เครื่องมือ$/, 'Step $1: Processing tool results'],
    [/^ขั้นตอน\s*(\d+(?:\/\d+)?):\s*กำลังอ่านข้อความเพิ่มเติมและประมวลผลรวม$/, 'Step $1: Processing follow-up instructions'],
    [/^ขั้นตอน\s*(\d+(?:\/\d+)?):\s*รอผู้ใช้อนุมัติสิทธิ์$/, 'Step $1: Awaiting user approval'],
    [/^ขั้นตอน\s*(\d+(?:\/\d+)?):\s*กำลังประกอบคำตอบสุดท้าย$/, 'Step $1: Composing final answer'],
    [/^(?:เรียกใช้|เริ่มใช้)\s+(.+)$/, 'Running $1'],
    [/^กำลังรัน\s+(.+)$/, 'Running $1'],
    [/^สำเร็จ:\s*(.+?)\s*\((\d+)\s*ms\)$/, 'Done: $1 ($2 ms)'],
    [/^ผิดพลาด:\s*(.+?)\s*\((\d+)\s*ms\)$/, 'Error: $1 ($2 ms)'],
    [/^กำลังใช้เครื่องมือ\s+(.+)$/, 'Using tool $1'],
    [/^ใช้เครื่องมือ\s+(.+)$/, 'Used tool $1'],
    [/^กำลังทำงาน\s*\(([^)]+)\)$/, 'Working ($1)'],
    [/^(\d+)\s*ช่องทาง$/, '$1 channel(s)'],
    [/^·?\s*(\d+)\s*ห้อง\s*·?$/, (m, n) => m.replace(/(\d+)\s*ห้อง/, '$1 room(s)')],
    [/^(.+?)\s*·\s*ยังไม่ใส่ Token$/, '$1 · No Token set'],
    [/^ข้อความเดิม:\s*(.+)$/, 'Original: $1'],
    [/^รายวัน\s+(.+)$/, 'Daily $1'],
    [/^ทุกๆ\s+(\d+)\s*นาที$/, 'Every $1 min'],
    [/^แจ้งเตือน:\s*(.+)$/, 'Notify: $1'],
    [/^รันล่าสุด:\s*(.+)$/, 'Last run: $1'],
    [/^(@\S+)\s*·\s*(\d+)\s*ไฟล์$/, '$1 · $2 file(s)'],
    [/^(.+?)\s*\(กำลังใช้งาน\)(.*)$/, '$1 (Active)$2'],
    [/^(.+?)\s*\(แนะนำ\)$/, '$1 (Recommended)'],
    [/^ตั้งค่าเริ่มต้นสำเร็จ!\s*พร้อมคุยกับ\s*(@\S+)\s*ได้เลย$/, 'Setup complete! Ready to chat with $1'],
    [/^กำลังโฟกัส:\s*(.+)$/, 'Focused: $1'],
    [/^ซิงก์เครื่องมือ MCP\s*(\d+)\s*ตัวแล้ว$/, 'Synced $1 MCP tool(s)'],
    [/^อัปเดต repo_map\.md\s*\((\d+)\s*บรรทัด\)$/, 'Updated repo_map.md ($1 lines)'],
    [/^ลบช่องทาง\s+(.+?)\s+แล้ว$/, 'Deleted channel $1'],
    [/^(\d+)\s*งาน$/, '$1 job(s)'],
    [/^ทั้งหมด\s*\((\d+)\s*งาน\)$/, 'All ($1 jobs)'],
    [/^(@\S+)\s*\((\d+)\s*งาน\)$/, '$1 ($2 jobs)'],
    [/^เข้าสู่\s+(@\S+)$/, 'Into $1'],
    [/^→\s*เข้าสู่\s+(@\S+)$/, '→ Into $1'],
    [/^(@\S+)\s*\(โปรไฟล์หลัก\)$/, '$1 (Default Profile)'],
    [/^กำลังตั้งค่าให้โปรไฟล์\s+(@\S+)$/, 'Configuring profile $1'],
    [/^ไม่สามารถดูดจาก\s+(@\S+)\s+เข้าสู่ตัวเองได้(?:ครับ)?$/, 'Cannot clone from $1 into itself'],
    [/^ไม่สามารถดูดการตั้งค่าจาก\s+(@\S+)\s+เข้าสู่ตัวเองได้(?:ครับ)?$/, 'Cannot clone settings from $1 into itself'],
    [/^ดูดคลังโมเดลจาก\s+(@\S+)\s+เข้าสู่\s+(@\S+)\s+สำเร็จ$/, 'Cloned model library from $1 into $2'],
    [/^ดูดการตั้งค่าจาก\s+(@\S+)\s+เข้าสู่\s+(@\S+)\s+สำเร็จ\s*\(Real-Time\)$/, 'Cloned settings from $1 into $2 (Real-Time)'],
    [/^จูนแล้ว\s*·\s*ลำโพง\s*(\d+)ms\s*\/\s*ไมค์\s*(\d+)ms\s*\(แม่นยำ\s*(\d+)%\)$/, 'Calibrated · Speaker $1ms / Mic $2ms ($3% accuracy)'],
    [/^ดีเลย์\s*(\d+)\s*ms\s*·\s*พร้อมใช้งาน$/, 'Delay $1 ms · Ready'],
    [/^(\d+)\s*โมเดล$/, '$1 model(s)'],
    [/^·\s*(เริ่มตัวที่ 1 เสมอ|เรียงวนลูป \(1→2→3\)|สุ่ม|กระจายโหลด \(น้อยสุด\/วัน\))\s*·\s*(.+)$/, (m, r, tail) => {
      const rm = { 'เริ่มตัวที่ 1 เสมอ': 'Always Start #1', 'เรียงวนลูป (1→2→3)': 'Round-Robin (1→2→3)', 'สุ่ม': 'Random', 'กระจายโหลด (น้อยสุด/วัน)': 'Least Daily Req' };
      return `· ${rm[r] || r} · ${tail}`;
    }],
    [/^(429|5xx)\s*\(วิ\)\s*:?$/, '$1 (s):'],
    [/^คีย์ทั้งหมด\s*(\d+)\s*·\s*ติดคูลดาวน์\s*(\d+)\s*·\s*สำเร็จ\s*(\d+)\s*·\s*Error\s*(\d+)\s*·\s*ใช้ Fallback\s*(\d+)\s*ครั้ง$/, 'Total Keys $1 · Cooling $2 · Success $3 · Errors $4 · Fallbacks $5'],
    [/^ยังไม่มีรายการ AI Cron Job(.*?)\s*—\s*กดปุ่ม "\+ สร้างงาน Cron" ด้านบนเพื่อเริ่มต้นได้เลย$/, 'No AI Cron Jobs yet$1 — click "+ New Cron Job" above to get started'],
    [/^เครื่องมือในเครื่อง:\s*cloudflared=(.+?)\s*·\s*ngrok=(.+?)\s*·\s*Standalone Hub\s*\(:(\d+)\)=(.+)$/, (m, a, b, port, c) => {
      const tr = (s) => s.replace(/พร้อม/g, 'Ready').replace(/ยังไม่ติดตั้ง/g, 'Not installed').replace(/ออนไลน์/g, 'Online').replace(/ยังไม่รัน \(รันด้วย \.\/start_tunnel_hub\.sh\)/g, 'Offline (run ./start_tunnel_hub.sh)').trim();
      return `Local Tools: cloudflared=${tr(a)} · ngrok=${tr(b)} · Standalone Hub (:${port})=${tr(c)}`;
    }],
    [/^ตรวจพบ cloudflared รันเป็น OS Service ภายนอก Prisma อยู่แล้ว \(หากต้องการควบคุมจากหน้านี้ ให้ใส่ Public Base URL \+ Token แล้วกดบันทึก\)$/, 'Detected cloudflared running as an external OS Service (to manage it here, enter Public Base URL + Token and click Save)'],
  ];

  async function ensurePhrasesEn() {
    if (_phrasesEn !== null) return _phrasesEn;
    try {
      const res = await fetch('/static/i18n/phrases-en.json', { cache: 'no-store' });
      if (res.ok) {
        _phrasesEn = await res.json();
        return _phrasesEn;
      }
    } catch {}
    _phrasesEn = {};
    return _phrasesEn;
  }

  function lookupPhrase(origText, locale, bundle, phrasesEn) {
    if (!origText || locale === 'th') return origText;
    const norm = origText.replace(/\s+/g, ' ').trim();
    if (!norm || !THAI_RE.test(norm)) return origText;

    // 1. Exact match in active locale bundle
    if (bundle && bundle[norm]) return bundle[norm];
    // 2. Exact match in full English phrase dictionary
    if (phrasesEn && phrasesEn[norm]) return phrasesEn[norm];
    // 2.5 Locale-native relative timestamps across all 10 languages
    const rtMap = REL_TIME_UNITS[locale] || REL_TIME_UNITS.en;
    for (const [rRe, uKey] of REL_TIME_RES) {
      if (rRe.test(norm)) return norm.replace(rRe, rtMap[uKey]);
    }
    // 3. Dynamic regex patterns (version badges, timestamps, counts, voice/update status)
    for (const [re, rep] of DYNAMIC_PATTERNS) {
      if (re.test(norm)) return norm.replace(re, rep);
    }
    // 3.5 Bullet prefix ("• X" / "● X") or Numbered heading ("1. X") fallback
    const bm = norm.match(/^([•●])\s*(.+)$/);
    if (bm) {
      const rest = lookupPhrase(bm[2].trim(), locale, bundle, phrasesEn);
      if (rest !== bm[2].trim()) return `${bm[1]} ${rest}`;
    }
    const nm = norm.match(/^(\d+\.\s*)(.+)$/);
    if (nm) {
      const rest = lookupPhrase(nm[2].trim(), locale, bundle, phrasesEn);
      if (rest !== nm[2].trim()) return `${nm[1]}${rest}`;
    }
    // 4. Parenthetical "A (B)" fallback split
    const pm = norm.match(/^(.+?)\s*\(([^()]{2,})\)\s*$/);
    if (pm) {
      const a = lookupPhrase(pm[1].trim(), locale, bundle, phrasesEn);
      const b = lookupPhrase(pm[2].trim(), locale, bundle, phrasesEn);
      if (a !== pm[1].trim() || b !== pm[2].trim()) {
        return `${a} (${b})`;
      }
    }
    // 5. Multiline fallback (e.g. merged tooltip lines)
    if (origText.includes('\n')) {
      const lines = origText.split('\n');
      let changed = false;
      const out = lines.map((ln) => {
        const tr = lookupPhrase(ln, locale, bundle, phrasesEn);
        if (tr !== ln) changed = true;
        return tr;
      });
      if (changed) return out.join('\n');
    }
    return origText;
  }

  const PrismaI18n = {
    locale: 'th',
    dir: 'ltr',
    bundle: {},
    availableLocales: [
      { code: 'th', name: 'ไทย (Thai)', dir: 'ltr' },
      { code: 'en', name: 'English', dir: 'ltr' },
      { code: 'ja', name: '日本語 (Japanese)', dir: 'ltr' },
      { code: 'zh', name: '中文 (Chinese)', dir: 'ltr' },
      { code: 'ko', name: '한국어 (Korean)', dir: 'ltr' },
      { code: 'es', name: 'Español (Spanish)', dir: 'ltr' },
      { code: 'fr', name: 'Français (French)', dir: 'ltr' },
      { code: 'de', name: 'Deutsch (German)', dir: 'ltr' },
      { code: 'vi', name: 'Tiếng Việt (Vietnamese)', dir: 'ltr' },
      { code: 'ar', name: 'العربية (Arabic)', dir: 'rtl' },
    ],

    onChange(fn) {
      if (typeof fn === 'function') _listeners.add(fn);
      return () => _listeners.delete(fn);
    },

    translateText(text) {
      return lookupPhrase(String(text || ''), this.locale, this.bundle, _phrasesEn);
    },

    async init(preferredLocale) {
      try {
        const res = await fetch('/api/i18n/locales', { cache: 'no-store' });
        if (res.ok) {
          const data = await res.json();
          if (Array.isArray(data.locales) && data.locales.length) {
            this.availableLocales = data.locales;
          }
        }
      } catch {}

      const saved = (function () {
        try { return localStorage.getItem(STORAGE_KEY); } catch { return null; }
      })();
      const browserLang = (navigator.language || 'en').split('-')[0].toLowerCase();
      const target = preferredLocale || saved || browserLang || 'en';
      await this.setLocale(target, false);
      this._ensureObserver();
    },

    _ensureObserver() {
      if (_observer || typeof MutationObserver === 'undefined' || !document || !document.body) return;
      _observer = new MutationObserver((records) => {
        if (_isApplying || this.locale === 'th') return;
        let hasThai = false;
        for (const r of records) {
          if (r.type === 'characterData') {
            if (THAI_RE.test(r.target.nodeValue || '')) { hasThai = true; break; }
          } else if (r.type === 'attributes') {
            const v = r.target && r.target.getAttribute ? r.target.getAttribute(r.attributeName) : '';
            if (THAI_RE.test(v || '')) { hasThai = true; break; }
          } else if (r.addedNodes && r.addedNodes.length) {
            for (const n of r.addedNodes) {
              if (n.nodeType === 1 && n.classList && (n.classList.contains('ps-menu') || n.classList.contains('ps-wrap'))) continue;
              if (THAI_RE.test(n.textContent || '')) { hasThai = true; break; }
            }
            if (hasThai) break;
          }
        }
        if (!hasThai) return;
        clearTimeout(_mutTimer);
        _mutTimer = setTimeout(() => {
          this.applyToDOM(document.body);
        }, 60);
      });
      _observer.observe(document.body, {
        childList: true,
        subtree: true,
        characterData: true,
        attributes: true,
        attributeFilter: ['placeholder', 'title', 'aria-label', 'data-prisma-tip'],
      });
    },

    async setLocale(langCode, persist = true) {
      const code = String(langCode || 'en').toLowerCase().split('-')[0];
      try {
        const res = await fetch(`/static/i18n/${encodeURIComponent(code)}.json`, { cache: 'no-store' });
        if (res.ok) {
          this.bundle = await res.json();
          this.locale = code;
        }
      } catch {}
      if (this.locale !== 'th') {
        await ensurePhrasesEn();
      }
      if (persist) {
        try { localStorage.setItem(STORAGE_KEY, this.locale); } catch {}
      }
      const dir = this.bundle['meta.dir'] || (RTL_LANGS.has(this.locale) ? 'rtl' : 'ltr');
      this.dir = dir;
      if (document && document.documentElement) {
        document.documentElement.lang = this.locale;
        document.documentElement.dir = dir;
      }
      if (document && this.bundle['app.title']) {
        document.title = this.bundle['app.title'];
      }
      this.applyToDOM(document);
      this._syncLangBadges();
      if (typeof global.refreshAllCustomSelects === 'function') {
        try { global.refreshAllCustomSelects(); } catch {}
      }
      if (global.prismaStore) {
        global.prismaStore.set({ locale: this.locale, dir });
      }
      _listeners.forEach((fn) => {
        try { fn(this.locale, this.bundle, dir); } catch {}
      });
      return this.locale;
    },

    _syncLangBadges() {
      if (!document) return;
      const codeUp = String(this.locale || 'en').toUpperCase();
      ['quickLangCode', 'smLangCode'].forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.textContent = codeUp;
      });
    },

    tr(text) {
      const s = String(text || '');
      if (!s || this.locale === 'th') return s;
      return lookupPhrase(s, this.locale, this.bundle, _phrasesEn);
    },

    t(key, params = null, fallback = '') {
      let text = (this.bundle && this.bundle[key]) || fallback || key;
      if (params && typeof params === 'object') {
        for (const [k, v] of Object.entries(params)) {
          text = text.replaceAll(`{${k}}`, String(v));
        }
      }
      return text;
    },

    applyToDOM(root = document) {
      if (!root || !root.querySelectorAll || _isApplying) return;
      _isApplying = true;
      try {
        root.querySelectorAll('[data-i18n]').forEach((el) => {
          const key = el.getAttribute('data-i18n');
          if (key && this.bundle[key]) el.textContent = this.bundle[key];
        });
        root.querySelectorAll('[data-i18n-placeholder]').forEach((el) => {
          const key = el.getAttribute('data-i18n-placeholder');
          if (key && this.bundle[key]) el.setAttribute('placeholder', this.bundle[key]);
        });
        root.querySelectorAll('[data-i18n-title]').forEach((el) => {
          const key = el.getAttribute('data-i18n-title');
          if (key && this.bundle[key]) el.setAttribute('title', this.bundle[key]);
        });
        root.querySelectorAll('[data-i18n-aria-label]').forEach((el) => {
          const key = el.getAttribute('data-i18n-aria-label');
          if (key && this.bundle[key]) el.setAttribute('aria-label', this.bundle[key]);
        });

        const attrs = ['placeholder', 'title', 'aria-label', 'data-prisma-tip'];
        root.querySelectorAll('[placeholder],[title],[aria-label],[data-prisma-tip]').forEach((el) => {
          for (const attr of attrs) {
            if (!el.hasAttribute(attr) || el.hasAttribute(`data-i18n-${attr}`)) continue;
            const origKey = `data-i18n-orig-${attr}`;
            let orig = el.getAttribute(origKey);
            const cur = el.getAttribute(attr) || '';
            if (orig === null || (THAI_RE.test(cur) && cur !== orig)) {
              if (!THAI_RE.test(cur)) continue;
              el.setAttribute(origKey, cur);
              orig = cur;
            }
            const next = lookupPhrase(orig, this.locale, this.bundle, _phrasesEn);
            if (next !== cur) el.setAttribute(attr, next);
          }
        });

        const walkRoot = root === document ? document.body : root;
        if (walkRoot && typeof document.createTreeWalker === 'function') {
          const walker = document.createTreeWalker(walkRoot, NodeFilter.SHOW_TEXT);
          let node;
          while ((node = walker.nextNode())) {
            const parent = node.parentElement;
            if (!parent || SKIP_TAGS.has(parent.tagName)) continue;
            if (parent.hasAttribute('data-i18n')) continue;
            if (parent.closest && parent.closest(SKIP_CONTENT_SEL)) continue;
            let orig = _origTextMap.get(node);
            const cur = node.nodeValue || '';
            if (orig === undefined || (THAI_RE.test(cur) && cur !== orig)) {
              if (!THAI_RE.test(cur)) continue;
              _origTextMap.set(node, cur);
              orig = cur;
            }
            const translated = lookupPhrase(orig, this.locale, this.bundle, _phrasesEn);
            if (translated !== orig) {
              const lead = (orig.match(/^\s*/) || [''])[0];
              const trail = (orig.match(/\s*$/) || [''])[0];
              const nextVal = lead + translated + trail;
              if (node.nodeValue !== nextVal) node.nodeValue = nextVal;
            } else if (this.locale === 'th' && node.nodeValue !== orig) {
              node.nodeValue = orig;
            }
          }
        }
      } finally {
        _isApplying = false;
      }
    },
  };

  global.PrismaI18n = PrismaI18n;
})(window);
