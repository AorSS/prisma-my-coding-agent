---
name: web_chat_media
description: Send local images, screenshots, charts, and files directly into Prisma Web Chat using send_media_to_chat or desktop_control without broken local filesystem paths.
---

# Web Chat Media Delivery Skill

When the user asks to see a screenshot, generated image, chart, or local file directly inside **Web Chat**:

1. **NEVER embed raw OS filesystem paths** like `![shot](/home/user/Desktop/shot.png)` or `/tmp/shot.png` in Markdown — the browser cannot load OS paths directly and `/api/uploads/...` will return 404 unless the file is staged into the active session uploads directory.
2. **Use `desktop_control` for Desktop Screenshots:**
   - `desktop_control(action="screenshot")` automatically stages the PNG into the active session uploads folder and returns `chat_image_url` and `chat_markdown`.
   - Paste the returned `chat_markdown` verbatim into your Web Chat reply so the image renders inline immediately.
3. **Use `send_media_to_chat` for Any Local File or External Capture:**
   - Call `send_media_to_chat(path="/path/to/file.png", caption="Description", kind="image")`.
   - It copies the file safely into `/api/uploads/<session_id>/<filename>` and returns `markdown` (`![Description](/api/uploads/...)`).
   - Paste the exact returned `markdown` into your Web Chat reply.
4. **Chat vs. Present Board:**
   - Send standard images (`![alt](url)`) and code blocks directly in **Web Chat**.
   - Use `manage_stage_board(action="present_add", ...)` for interactive `flowchart`, `mindmap`, `chart`, `html`, `video`, `3d`, or `url` boards — and if the user explicitly asks to present an image on the Present Board, pass `user_pin=True` (or `kind='html'`).
