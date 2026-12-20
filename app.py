import io
import os
import re
import tempfile
import zipfile
import numpy as np
import streamlit as st
from PIL import Image, ImageDraw, ImageFont

# Pillow compatibility fix for MoviePy 1.x
if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS

from moviepy.editor import AudioFileClip, CompositeAudioClip, CompositeVideoClip, ImageClip, VideoFileClip
from yt_dlp import YoutubeDL

st.set_page_config(
    page_title="Motivatedchristian Shorts Studio",
    page_icon="✝️",
    layout="centered",
)

if os.path.exists("banner.png"):
    st.image("banner.png", use_container_width=True)

st.title("✝️ Motivatedchristian: Telugu Shorts & Lyrics Studio")
st.caption("Slice HD 9:16 Shorts, burn Telugu lyrics with your uploaded fonts, and download everything in one ZIP.")

FONT_FILES = [
    "NotoSansTelugu.ttf",
    "Ramabhadra.ttf",
    "AnekTelugu.ttf",
]

for key, default in [
    ("zip_bytes", None),
    ("clip_count", 0),
    ("metadata_list", []),
    ("status_msg", ""),
]:
    if key not in st.session_state:
        st.session_state[key] = default


def parse_timestamp(ts: str) -> float:
    ts = ts.strip()
    parts = [float(p) for p in ts.split(":")]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    raise ValueError(f"Invalid timestamp: {ts}")


def parse_ranges(raw: str, total_sec: int) -> list[tuple[float, float]]:
    ranges = []
    for chunk in re.split(r"[,\n]+", raw.strip()):
        if not chunk.strip() or "-" not in chunk:
            continue
        start_s, end_s = chunk.split("-", 1)
        start_t = max(0.0, parse_timestamp(start_s))
        end_t = min(float(total_sec), parse_timestamp(end_s))
        if end_t > start_t:
            ranges.append((start_t, end_t))
    return ranges


def load_telugu_font(size: int, preferred_font: str = "NotoSansTelugu.ttf"):
    ordered = [preferred_font] + [f for f in FONT_FILES if f != preferred_font]
    for fname in ordered:
        if os.path.exists(fname):
            try:
                return ImageFont.truetype(fname, size=size), fname
            except OSError:
                continue
    return ImageFont.load_default(), "default"


def make_lyric_overlay_frame(
    width: int,
    height: int,
    lines: list[str],
    preferred_font: str,
) -> tuple[np.ndarray, str]:
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    font_size = max(30, int(width * 0.055))
    font, used_font = load_telugu_font(font_size, preferred_font)

    band_top = int(height * 0.64)
    band_bottom = int(height * 0.81)
    draw.rectangle([0, band_top, width, band_bottom], fill=(0, 0, 0, 145))

    y = band_top + 18
    for line in lines[:3]:
        line = line.strip()
        if not line:
            continue
        bbox = draw.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        x = max(24, (width - tw) // 2)
        for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2)]:
            draw.text((x + dx, y + dy), line, font=font, fill=(0, 0, 0, 235))
        draw.text((x, y), line, font=font, fill=(255, 248, 220, 255))
        y += th + 14

    return np.array(overlay), used_font


def build_caption_pack(count: int, source_credit: str, custom_lines: list[str]) -> tuple[list[dict], str]:
    templates = [
        (
            "దేవుని శాంతి మీ హృదయాలను ఏలునుగాక 🙏✨ #TeluguChristian #Shorts",
            "ప్రతి కష్టంలోనూ తోడుండే దేవుని కృపను స్మరించుకుందాం. ఆత్మీయ ప్రోత్సాహం కోసం షేర్ చేయండి.",
        ),
        (
            "నీ నమ్మకం ఎన్నడూ వ్యర్థం కాదు 📖🔥 #BiblePromise #TeluguShorts",
            "వాక్యంలోని ఆశతో ముందుకు సాగుదాం. మీ ప్రార్థన అభ్యర్థనలను కామెంట్లలో పంచుకోండి.",
        ),
        (
            "ఆరాధనలో ఆత్మిక బలం 🕊️🎶 #TeluguWorship #ChristianShorts",
            "ప్రశాంతమైన హృదయంతో దేవుని సన్నిధిని అనుభవించండి. మరిన్ని షార్ట్స్ కోసం సబ్‌స్క్రైబ్ చేయండి.",
        ),
        (
            "ప్రార్థనకు ఉన్న శక్తి 🙏💫 #PrayerPower #TeluguDevotional",
            "నమ్మకంతో చేసిన ప్రార్థనకు తప్పక జవాబు లభిస్తుంది. కుటుంబ సభ్యులకు ఫార్వర్డ్ చేయండి.",
        ),
    ]

    items = []
    txt_lines = ["MOTIVATEDCHRISTIAN - SHORTS CAPTION PACK", "=" * 44, ""]
    for i in range(count):
        title, base_desc = templates[i % len(templates)]
        lyric_hint = custom_lines[i % len(custom_lines)] if custom_lines else ""
        credit_line = f"\nCredit / Reference: {source_credit}" if source_credit.strip() else ""
        desc = (
            f"{base_desc}\n"
            f"{'Lyric Focus: ' + lyric_hint + chr(10) if lyric_hint else ''}"
            f"{credit_line}\n\n"
            "#MotivatedChristian #TeluguChristian #JesusSaves #TeluguWorship #ChristianShorts"
        ).strip()
        items.append({"index": i + 1, "title": title, "description": desc})

        txt_lines.extend([
            f"--- SHORT {i + 1} ---",
            f"YouTube Title: {title}",
            f"Description:\n{desc}",
            f"Instagram / WhatsApp: {title.split('#')[0].strip()} | #TeluguChristian #Reels",
            "",
        ])

    return items, "\n".join(txt_lines)


# --- Inputs ---
uploaded_file = st.file_uploader("Upload Long Video (.mp4 / .mov):", type=["mp4", "mov"])
yt_url = st.text_input("Or Paste YouTube Video Link (optional):")

col_a, col_b = st.columns(2)
with col_a:
    mode = st.radio("Slicing Mode", ["Auto Intervals", "Manual Timestamps (MM:SS-MM:SS)"])
with col_b:
    num_clips = st.slider("Shorts Count (Auto)", min_value=1, max_value=10, value=5)

clip_duration = st.slider("Clip Length (seconds, Auto)", min_value=15, max_value=60, value=30)
manual_ranges_raw = ""
if mode == "Manual Timestamps (MM:SS-MM:SS)":
    manual_ranges_raw = st.text_area(
        "Enter ranges (comma or newline separated)",
        placeholder="00:45-01:15, 02:30-03:00",
        height=70,
    )

with st.expander("🎼 Telugu Lyrics Overlay & Copyright-Safe Prep (Optional)", expanded=True):
    enable_lyrics = st.checkbox("Burn Telugu lyrics / verse lines onto Shorts")
    selected_font = st.selectbox("Telugu Lyric Font", FONT_FILES, index=0)
    lyrics_raw = st.text_area(
        "Telugu Lyrics / Verse Lines (one line per short or block)",
        placeholder="నీ కృప నాకు చాలు ప్రభువా\nప్రతి ఉదయం కొత్త ఆశతో నింపుము",
        height=90,
    )
    bg_audio_file = st.file_uploader(
        "Optional Royalty-Free / CC0 Backing Track (.mp3 / .wav)",
        type=["mp3", "wav"],
    )
    audio_mix_vol = st.slider("Backing Track Volume", 0.05, 0.40, 0.15, 0.05)
    source_credit = st.text_input(
        "Original Source / Remix Credit (for Description)",
        placeholder="e.g., Remix / Devotional reflection on public sermon",
    )

c_gen, c_rst = st.columns([3, 1])
generate_clicked = c_gen.button("🚀 Generate HD Shorts ZIP", type="primary", use_container_width=True)
if c_rst.button("🔄 Reset", use_container_width=True):
    for key, default in [
        ("zip_bytes", None),
        ("clip_count", 0),
        ("metadata_list", []),
        ("status_msg", ""),
    ]:
        st.session_state[key] = default
    st.rerun()

if generate_clicked:
    with tempfile.TemporaryDirectory() as tmp_dir:
        src_path = os.path.join(tmp_dir, "source_video.mp4")
        audio_path = None
        ready = False

        if uploaded_file is not None:
            with open(src_path, "wb") as f:
                f.write(uploaded_file.getbuffer())
            ready = True
        elif yt_url.strip():
            with st.spinner("Downloading source video..."):
                ydl_opts = {
                    "format": "b[ext=mp4]/b",
                    "outtmpl": src_path,
                    "overwrites": True,
                    "noplaylist": True,
                }
                try:
                    with YoutubeDL(ydl_opts) as ydl:
                        ydl.download([yt_url.strip()])
                    ready = os.path.exists(src_path)
                except Exception as exc:
                    st.error(f"YouTube download failed ({exc}). Try uploading an MP4 directly.")

        if bg_audio_file is not None:
            audio_path = os.path.join(tmp_dir, f"bed_{bg_audio_file.name}")
            with open(audio_path, "wb") as f:
                f.write(bg_audio_file.getbuffer())

        if ready and os.path.exists(src_path):
            lyric_blocks = [line.strip() for line in lyrics_raw.splitlines() if line.strip()]
            zip_buf = io.BytesIO()
            clip_files_meta = 0
            used_fonts = set()

            with st.spinner("Rendering vertical 9:16 HD Shorts..."):
                video = VideoFileClip(src_path)
                try:
                    total_sec = int(video.duration or 0)
                    if mode == "Manual Timestamps (MM:SS-MM:SS)":
                        segments = parse_ranges(manual_ranges_raw, total_sec)
                    else:
                        interval = max(clip_duration, total_sec // max(1, num_clips))
                        segments = []
                        for i in range(num_clips):
                            s = i * interval
                            if s >= total_sec:
                                break
                            segments.append((s, min(s + clip_duration, total_sec)))

                    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
                        for idx, (start_t, end_t) in enumerate(segments, start=1):
                            sub = video.subclip(start_t, end_t)
                            w, h = sub.size
                            target_w = int(h * 9 / 16)
                            if target_w < w:
                                x1 = int((w - target_w) / 2)
                                sub = sub.crop(x1=x1, y1=0, x2=x1 + target_w, y2=h)

                            if sub.w > 1080:
                                sub = sub.resize(width=1080)

                            if enable_lyrics and lyric_blocks:
                                chunk = lyric_blocks[
                                    (idx - 1) % len(lyric_blocks) : (idx - 1) % len(lyric_blocks) + 2
                                ]
                                overlay_arr, used_font = make_lyric_overlay_frame(
                                    sub.w, sub.h, chunk, selected_font
                                )
                                used_fonts.add(used_font)
                                lyric_clip = (
                                    ImageClip(overlay_arr)
                                    .set_duration(sub.duration)
                                    .set_position((0, 0))
                                )
                                sub = CompositeVideoClip([sub, lyric_clip])

                            if audio_path and os.path.exists(audio_path):
                                bed = AudioFileClip(audio_path).volumex(audio_mix_vol)
                                if bed.duration < sub.duration:
                                    loops = int(sub.duration // bed.duration) + 1
                                    bed = CompositeAudioClip(
                                        [bed.set_start(k * bed.duration) for k in range(loops)]
                                    ).subclip(0, sub.duration)
                                else:
                                    bed = bed.subclip(0, sub.duration)
                                base_audio = sub.audio.volumex(0.85) if sub.audio else None
                                tracks = [t for t in [base_audio, bed] if t is not None]
                                if tracks:
                                    sub = sub.set_audio(CompositeAudioClip(tracks))

                            out_file = os.path.join(tmp_dir, f"short_{idx}_t{int(start_t)}s.mp4")
                            sub.write_videofile(
                                out_file,
                                codec="libx264",
                                audio_codec="aac",
                                fps=30,
                                preset="fast",
                                bitrate="3500k",
                                logger=None,
                            )
                            zf.write(out_file, os.path.basename(out_file))
                            clip_files_meta += 1

                        meta_items, caption_pack_txt = build_caption_pack(
                            max(1, clip_files_meta),
                            source_credit,
                            lyric_blocks,
                        )
                        zf.writestr("captions.txt", caption_pack_txt.encode("utf-8"))
                finally:
                    video.close()

            zip_buf.seek(0)
            st.session_state.zip_bytes = zip_buf.getvalue()
            st.session_state.clip_count = clip_files_meta
            st.session_state.metadata_list = meta_items
            font_note = f" (font: {', '.join(sorted(used_fonts))})" if used_fonts else ""
            st.session_state.status_msg = (
                f"Generated {clip_files_meta} HD Shorts + captions.txt in one ZIP{font_note}."
            )

if st.session_state.zip_bytes:
    st.success(st.session_state.status_msg)
    st.download_button(
        label=f"📦 Download All {st.session_state.clip_count} Shorts & Captions (.ZIP)",
        data=st.session_state.zip_bytes,
        file_name="motivatedchristian_shorts_pack.zip",
        mime="application/zip",
        use_container_width=True,
    )

    st.markdown("### 📝 Ready-to-Use Titles & Captions (Persists Until Reset)")
    for item in st.session_state.metadata_list:
        with st.expander(f"Short {item['index']} Metadata"):
            st.text_input(f"Title {item['index']}", value=item["title"], key=f"t_{item['index']}")
            st.text_area(f"Description {item['index']}", value=item["description"], height=120, key=f"d_{item['index']}")
