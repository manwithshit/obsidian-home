#!/usr/bin/env python3
"""
一键生成专属 Obsidian 可视化工作台首页（0 第三方插件 · 原生 Bases · 不动原目录）

用法：
  python3 generate_obsidian_home.py /你的/Obsidian/库路径
  python3 generate_obsidian_home.py /你的/Obsidian/库路径 --no-menu

交互运行先生成首页，再按需换颜色、调项目。个人选择保存在当前库 .obsidian/lazy-home.json。
写入前会核验文件归属与配置完整性：不会覆盖非本工具生成的同名首页或样式，不会删除封面目录里的自有 SVG，
遇到损坏的 Obsidian 配置文件时会安全中止并保留原件。具体写入范围见 README。
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote

HOME_FILENAME = "我的工作台首页.md"
CSS_SNIPPET_NAME = "lazy-home"
ASSET_REL_DIR = Path("附件") / "工作台封面"

SKIP_DIRS = {
    ".obsidian",
    ".trash",
    ".git",
    ".github",
    ".vscode",
    "node_modules",
    "附件",
    "attachments",
    "assets",
    "images",
    "img",
    "media",
    "_assets",
    "templates",
    "模板",
    "scripts",
}

# 归档/系统类目录：保留在总笔记统计里，但不抢占活跃项目卡、待办聚合和底部精选画廊
ARCHIVE_OR_SYSTEM_HINTS = (
    "archive", "归档", "流产", "退役", "历史", "system", "系统", "migration", "backup", "备份", "diary",
)

LOW_SIGNAL_NOTE_HINTS = (
    "readme", "参考视频截图", "逐字稿", "字幕", "manifest", "changelog", "license",
)

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif"}

# ---------------------------------------------------------------------------
# 角色识别词典与预设视觉文案（同一套视觉系统，自动匹配不同库语义）
# ---------------------------------------------------------------------------

ARCHETYPES = {
    "reading": {
        "eyebrow": "书影与日常　/　READING ROOM",
        "default_title": "我的书影工作台",
        "rail_title": "正在读与常翻",
        "todo_title": "待读与想看清单",
        "recent_title": "最近写下的记录",
        "shelf_title": "书影与心情画廊",
        "shelf_sub": "按评分与近期记录精选",
        "keywords": [
            "读书", "书评", "书单", "书架", "阅读", "电影", "影评", "观影",
            "豆瓣", "摘录", "书摘", "小说", "心情", "随笔", "日记", "散文",
            "播客", "纪录片", "作者", "导演", "想看", "在读", "读完",
        ],
        "shelf_style": "book",
    },
    "study": {
        "eyebrow": "学习桌面　/　STUDY DESK",
        "default_title": "我的学习工作台",
        "rail_title": "当前课程与专题",
        "todo_title": "待刷试卷与复习清单",
        "recent_title": "最近更新的笔记",
        "shelf_title": "重点试卷与错题归档",
        "shelf_sub": "高频复习 · 点击直达原笔记",
        "keywords": [
            "试卷", "真题", "错题", "高数", "线代", "概率", "考研", "期末",
            "课程", "课堂", "作业", "英语", "单词", "作文", "专业课", "论文",
            "复习", "背诵", "考点", "题库", "实验", "公式", "刷题", "学习",
            "学分", "政治", "模考", "章节",
        ],
        "shelf_style": "study",
    },
    "work": {
        "eyebrow": "工作空间　/　WORKSPACE",
        "default_title": "我的项目工作台",
        "rail_title": "手头推进项目",
        "todo_title": "待办事项（全库聚合）",
        "recent_title": "最近编辑的文档",
        "shelf_title": "重点复盘与方案沉淀",
        "shelf_sub": "核心文档 · 点击直达原稿",
        "keywords": [
            "项目", "会议", "纪要", "周报", "月报", "复盘", "okr", "kpi",
            "prd", "需求", "客户", "汇报", "排期", "方案", "评审", "上线",
            "工作", "季度", "q1", "q2", "q3", "q4", "产品", "运营", "供应商",
            "1on1", "sync", "action", "待办", "合同", "预算", "增长",
        ],
        "shelf_style": "report",
    },
    "general": {
        "eyebrow": "知识空间　/　STUDIO",
        "default_title": "我的 Obsidian 工作台",
        "rail_title": "核心板块",
        "todo_title": "待办清单",
        "recent_title": "最近编辑的笔记",
        "shelf_title": "精选笔记画廊",
        "shelf_sub": "近期高频与长文精选",
        "keywords": [],
        "shelf_style": "journal",
    },
}

# ---------------------------------------------------------------------------
# 3 套预调配色主题（均支持浅色 / 深色模式自适应）
# ---------------------------------------------------------------------------

THEMES = {
    "editorial": {
        "label": "暖纸鼠尾草（默认）",
        "light": {"accent": "#45826d", "warm": "#c97c36", "slate": "#5c7fa8", "plum": "#a86580", "wash": "#f5f4f0"},
        "dark":  {"accent": "#6dc0a4", "warm": "#e6a865", "slate": "#89aee0", "plum": "#d48eaa", "wash": "rgba(245, 240, 232, 0.055)"},
        "palettes": [
            {"bg1": "#e7f0eb", "bg2": "#cfe2d8", "ink": "#1f3c32", "accent": "#3f7d68", "soft": "#5c9984"},
            {"bg1": "#f6ece1", "bg2": "#ebd5be", "ink": "#4a2e16", "accent": "#bc702d", "soft": "#d48d4d"},
            {"bg1": "#e8eef6", "bg2": "#d1def0", "ink": "#1e3148", "accent": "#4d729f", "soft": "#6e91bc"},
            {"bg1": "#f4e9ee", "bg2": "#e7d2dc", "ink": "#462333", "accent": "#9e5a77", "soft": "#bb7a95"},
            {"bg1": "#eff0e4", "bg2": "#dde0c6", "ink": "#343b1e", "accent": "#6d7d42", "soft": "#8a9a5d"},
            {"bg1": "#eceaf4", "bg2": "#dad5eb", "ink": "#2d2647", "accent": "#6a5d9c", "soft": "#897cb9"},
        ],
    },
    "ink": {
        "label": "书房青黛（典雅书卷风）",
        "light": {"accent": "#2f5d62", "warm": "#a65d3f", "slate": "#4a627a", "plum": "#7c5268", "wash": "#f4f2ec"},
        "dark":  {"accent": "#6bb2b8", "warm": "#df9574", "slate": "#89a5c2", "plum": "#c292ab", "wash": "rgba(232, 242, 242, 0.055)"},
        "palettes": [
            {"bg1": "#e3ecec", "bg2": "#c9dada", "ink": "#1a3336", "accent": "#2f5d62", "soft": "#4e8086"},
            {"bg1": "#f4e8e1", "bg2": "#e6cfc3", "ink": "#452417", "accent": "#a65d3f", "soft": "#c27a5d"},
            {"bg1": "#e6ebf0", "bg2": "#cdd7e2", "ink": "#1f2d3b", "accent": "#4a627a", "soft": "#6a849e"},
            {"bg1": "#efe7eb", "bg2": "#ded0d7", "ink": "#3a222f", "accent": "#7c5268", "soft": "#9b7287"},
            {"bg1": "#eeece3", "bg2": "#dcd8c8", "ink": "#333022", "accent": "#6e6848", "soft": "#8d8764"},
            {"bg1": "#e9eaf1", "bg2": "#d4d7e6", "ink": "#25293e", "accent": "#555d87", "soft": "#747ca6"},
        ],
    },
    "studio": {
        "label": "极简冷灰钴蓝（效率工作台）",
        "light": {"accent": "#2f6690", "warm": "#c46d3b", "slate": "#4f6d7a", "plum": "#6c5b7b", "wash": "#f2f4f7"},
        "dark":  {"accent": "#6ba6d6", "warm": "#e69767", "slate": "#89aebd", "plum": "#a895b8", "wash": "rgba(226, 236, 248, 0.06)"},
        "palettes": [
            {"bg1": "#e4eef6", "bg2": "#cbe0f0", "ink": "#183247", "accent": "#2f6690", "soft": "#4f86b0"},
            {"bg1": "#e7eef0", "bg2": "#cfe0e5", "ink": "#1e333b", "accent": "#4f6d7a", "soft": "#6e8d9b"},
            {"bg1": "#f6ebe4", "bg2": "#ebd4c5", "ink": "#472512", "accent": "#c46d3b", "soft": "#dc8a59"},
            {"bg1": "#ece9f1", "bg2": "#dad4e4", "ink": "#2c2235", "accent": "#6c5b7b", "soft": "#8a7999"},
            {"bg1": "#e8eff0", "bg2": "#d3e2e4", "ink": "#1d3538", "accent": "#3f7a80", "soft": "#5e979d"},
            {"bg1": "#eef0f4", "bg2": "#dce1ea", "ink": "#222936", "accent": "#51607a", "soft": "#71809b"},
        ],
    },
}

PALETTES = THEMES["editorial"]["palettes"]


@dataclass
class TaskItem:
    text: str
    note_rel: str
    note_title: str
    mtime: float
    from_dedicated: bool = False


@dataclass
class NoteInfo:
    path: Path
    rel_path: str
    title: str
    folder_parts: Tuple[str, ...]
    mtime: float
    word_count: int
    frontmatter: Dict[str, str] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    tasks: List[TaskItem] = field(default_factory=list)
    first_image: Optional[str] = None
    excerpt: str = ""
    rating: Optional[str] = None
    status: str = ""
    subtitle_meta: str = ""


# ---------------------------------------------------------------------------
# 轻量 Markdown / Frontmatter 解析（0 第三方依赖）
# ---------------------------------------------------------------------------

FM_RE = re.compile(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", re.DOTALL)
TAG_RE = re.compile(r"(?:^|\s)#([A-Za-z0-9_\-\u4e00-\u9fff/]{1,24})")
WIKI_IMG_RE = re.compile(r"!\[\[([^\]|#]+?)(?:\|[^\]]+)?\]\]")
MD_IMG_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
TASK_RE = re.compile(r"^\s*[-*+]\s+\[\s\]\s+(.+)$", re.MULTILINE)
HEADING_RE = re.compile(r"^#\s+(.+)$", re.MULTILINE)


def parse_frontmatter(text: str) -> Tuple[Dict[str, str], str]:
    m = FM_RE.match(text)
    if not m:
        return {}, text
    raw = m.group(1)
    body = text[m.end():]
    data: Dict[str, str] = {}
    current_key: Optional[str] = None
    list_buf: List[str] = []

    def flush():
        nonlocal current_key, list_buf
        if current_key and list_buf:
            data[current_key] = ", ".join(list_buf)
        current_key = None
        list_buf = []

    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("- ") and current_key:
            list_buf.append(s[2:].strip().strip("\"'"))
            continue
        if ":" in line and not line.startswith((" ", "\t")):
            flush()
            k, v = line.split(":", 1)
            k = k.strip().lower()
            v = v.strip()
            if not v:
                current_key = k
            else:
                v = v.strip("[]").strip("\"'")
                data[k] = v
    flush()
    return data, body


def clean_inline_md(text: str) -> str:
    text = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", text)
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"[`*_~>#]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def is_archive_or_system(parts: Tuple[str, ...]) -> bool:
    joined = "/".join(parts).lower()
    return any(h in joined for h in ARCHIVE_OR_SYSTEM_HINTS)


def is_valid_numeric_rating(val: Optional[str]) -> Optional[str]:
    if not val:
        return None
    s = val.strip().strip("\"'")
    if not s or s.lower() in {"null", "none", "nil", "~", "n/a", "-"}:
        return None
    if re.match(r"^\d+(?:\.\d+)?(?:/\d+)?$", s):
        return s
    return None


def extract_active_tasks(body: str, rel_posix: str, stem: str, mtime: float, is_dedicated: bool) -> List[TaskItem]:
    """提取未完成待办，遇到「暂缓 / 已完成 / 归档」章节标题后停止，避免把历史项塞进首页。"""
    tasks: List[TaskItem] = []
    for line in body.splitlines():
        if re.match(r"^#{1,3}\s+.*(?:暂缓|已完成|归档|暂停|挂起|历史|done|archived)", line, re.IGNORECASE):
            break
        m = re.match(r"^\s*[-*+]\s+\[\s\]\s+(.+)$", line)
        if not m:
            continue
        raw_t = clean_inline_md(m.group(1))
        # If task has a long parenthetical explanation like "主题（一大段说明...）", keep concise headline
        if len(raw_t) > 34:
            short_m = re.match(r"^([^（(]{8,36})[（(]", raw_t)
            if short_m:
                raw_t = short_m.group(1).strip(" ：:—-")
        if len(raw_t) >= 2:
            tasks.append(
                TaskItem(
                    text=raw_t[:42] + ("…" if len(raw_t) > 42 else ""),
                    note_rel=rel_posix[:-3],
                    note_title=stem,
                    mtime=mtime,
                    from_dedicated=is_dedicated,
                )
            )
    return tasks
def extract_excerpt(body: str) -> str:
    for line in body.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith(("#", ">", "-", "*", "+", "|", "```", "![", "---")):
            continue
        c = clean_inline_md(s)
        if len(c) >= 6:
            return c[:34] + ("…" if len(c) > 34 else "")
    return ""


def find_local_image(body: str, fm: Dict[str, str], vault: Path, note_path: Path, all_images: Dict[str, str]) -> Optional[str]:
    """
    4 级优先拾取用户已有的封面图（有真图一定优先用真图，绝不强行覆盖成默认图）：
      1. Frontmatter: cover / image / poster / banner / 封面（支持本地图、![[...]] 与 https 外链图）
      2. 正文第一张嵌图：![[xxx.jpg]] 或 ![](xxx.png / https://...)
      3. 同目录或附件目录的同名图 / 封面图（如 <笔记名>.jpg、cover.png、封面.jpg、PPT封面.png）
      4. 以上都找不到时返回 None，由上层自动生成高颜值矢量 SVG 兜底
    """
    note_top = note_path.relative_to(vault).parts[0] if len(note_path.relative_to(vault).parts) > 1 else ""

    def resolve_ref(ref: str) -> Optional[str]:
        if ref.startswith(("http://", "https://")):
            # Skip external SVG URLs that may fail hotlink or render weirdly as cover
            if ".svg" in ref.lower():
                return None
            return ref
        cand = Path(ref)
        if cand.suffix.lower() not in IMAGE_EXTS:
            return None
        if (vault / cand).is_file():
            return cand.as_posix()
        if (note_path.parent / cand).is_file():
            return (note_path.parent / cand).relative_to(vault).as_posix()
        # Only use global filename fallback if it stays within the same top-level folder
        g = all_images.get(cand.name)
        if g and (not note_top or g.startswith(note_top + "/")):
            return g
        return None

    # 1. Frontmatter cover/image/poster
    for key in ("cover", "image", "poster", "banner", "封面", "首图"):
        val = fm.get(key, "").strip().strip("\"'")
        if not val:
            continue
        m = re.match(r"!?\[\[([^\]|]+)", val)
        if m:
            val = m.group(1).strip()
        hit = resolve_ref(val)
        if hit:
            return hit

    # 2. First embedded image in body
    for m in WIKI_IMG_RE.finditer(body):
        hit = resolve_ref(m.group(1).strip())
        if hit:
            return hit

    for m in MD_IMG_RE.finditer(body):
        ref = m.group(1).strip().split()[0].strip("<>")
        if ref.startswith(("http://", "https://")):
            hit = resolve_ref(ref)
            if hit:
                return hit
            continue
        if Path(ref).suffix.lower() in IMAGE_EXTS:
            rel = (note_path.parent / ref).resolve()
            try:
                if rel.is_file():
                    return rel.relative_to(vault.resolve()).as_posix()
            except ValueError:
                pass

    # 3. Same-folder or attachment/covers folder image matching note stem or generic cover name
    stem = note_path.stem
    search_dirs = [
        note_path.parent,
        note_path.parent / "covers",
        note_path.parent / "封面",
        note_path.parent / "发布封面",
        note_path.parent / "附件" / stem,
        note_path.parent / "附件",
        vault / "附件" / stem,
    ]
    preferred_names = [stem, f"{stem}_封面", f"{stem}-cover", "cover", "封面", "首图", "PPT封面", "poster"]
    for sdir in search_dirs:
        if not sdir.is_dir():
            continue
        for pname in preferred_names:
            for ext in (".jpg", ".jpeg", ".png", ".webp", ".avif"):
                cand = sdir / f"{pname}{ext}"
                if cand.is_file():
                    try:
                        return cand.relative_to(vault).as_posix()
                    except ValueError:
                        pass
        # If in dedicated covers/封面 folder, pick first image cleanly
        if sdir.name in ("covers", "封面", "发布封面"):
            for cand in sorted(sdir.iterdir()):
                if cand.is_file() and cand.suffix.lower() in IMAGE_EXTS:
                    try:
                        return cand.relative_to(vault).as_posix()
                    except ValueError:
                        pass
    return None


def format_img_embed(img_ref: str) -> str:
    if img_ref.startswith(("http://", "https://")):
        return f"![]({img_ref})"
    return f"![[{img_ref}]]"


def scan_vault(vault: Path) -> Tuple[List[NoteInfo], Dict[str, str]]:
    all_images: Dict[str, str] = {}
    md_files: List[Path] = []

    for root, dirs, files in os.walk(vault):
        rel_root = Path(root).relative_to(vault)
        # Skip hidden / system dirs
        dirs[:] = [
            d for d in sorted(dirs)
            if not d.startswith(".") and d.lower() not in {".trash", "node_modules"}
        ]
        for fname in sorted(files):
            p = Path(root) / fname
            rel = p.relative_to(vault)
            if p.suffix.lower() in IMAGE_EXTS:
                # Don't treat our own generated covers as user source images
                if ASSET_REL_DIR.as_posix() not in rel.as_posix():
                    all_images.setdefault(fname, rel.as_posix())
            elif p.suffix.lower() == ".md":
                if rel.as_posix() == HOME_FILENAME:
                    continue
                if any(part.lower() in SKIP_DIRS for part in rel.parts[:-1]):
                    continue
                md_files.append(p)

    notes: List[NoteInfo] = []
    for p in md_files:
        try:
            raw = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        fm, body = parse_frontmatter(raw)
        rel = p.relative_to(vault)
        rel_posix = rel.as_posix()
        parts = rel.parts[:-1]

        title = fm.get("title") or p.stem
        # Strip numeric prefix only for display if folder has none? Keep basename clean
        title = title.strip("\"'")

        tags: List[str] = []
        for tk in ("tags", "tag", "categories", "category", "分类", "标签"):
            if fm.get(tk):
                for item in re.split(r"[,，\s]+", fm[tk]):
                    item = item.strip("# ").strip()
                    if item:
                        tags.append(item)
        for tm in TAG_RE.finditer(body):
            t = tm.group(1).strip("/")
            if t and not t.isdigit():
                tags.append(t)
        # Deduplicate preserving order
        tags = list(dict.fromkeys(tags))

        is_dedicated_todo = any(
            kw in p.stem.lower()
            for kw in ("待办", "todo", "清单", "任务", "计划", "inbox", "action", "复习计划", "书单")
        )
        mtime = p.stat().st_mtime
        tasks: List[TaskItem] = []
        if not is_archive_or_system(parts):
            tasks = extract_active_tasks(body, rel_posix, p.stem, mtime, is_dedicated_todo)

        rating = None
        for rk in ("rating", "score", "评分", "打分", "星级"):
            valid_r = is_valid_numeric_rating(fm.get(rk))
            if valid_r:
                rating = valid_r
                break

        status = ""
        for sk in ("status", "状态", "进度", "stage"):
            if fm.get(sk):
                status = fm[sk].strip()
                break

        meta_bits = []
        for mk in ("author", "director", "作者", "导演", "course", "科目", "学科", "owner", "类型", "type"):
            if fm.get(mk):
                meta_bits.append(fm[mk].strip())
                break
        if status:
            meta_bits.append(status)

        first_img = find_local_image(body, fm, vault, p, all_images)
        words = len(re.sub(r"\s+", "", body))

        notes.append(
            NoteInfo(
                path=p,
                rel_path=rel_posix,
                title=title,
                folder_parts=parts,
                mtime=mtime,
                word_count=words,
                frontmatter=fm,
                tags=tags,
                tasks=tasks,
                first_image=first_img,
                excerpt=extract_excerpt(body),
                rating=rating,
                status=status,
                subtitle_meta=" · ".join(meta_bits[:2]),
            )
        )

    notes.sort(key=lambda n: n.mtime, reverse=True)
    return notes, all_images


def detect_archetype(vault: Path, notes: List[NoteInfo]) -> str:
    corpus_parts = [vault.name.lower()]
    for n in notes:
        corpus_parts.append(n.rel_path.lower())
        corpus_parts.extend(t.lower() for t in n.tags)
        corpus_parts.extend(f"{k} {v}".lower() for k, v in n.frontmatter.items())
        # Add first 120 chars of excerpt/tasks
        corpus_parts.append(n.excerpt.lower())
    corpus = " ".join(corpus_parts)

    scores: Dict[str, int] = {}
    for key in ("reading", "study", "work"):
        sc = 0
        for kw in ARCHETYPES[key]["keywords"]:
            hits = corpus.count(kw.lower())
            if hits:
                # Cap per-keyword contribution so 1 repeated word doesn't skew
                sc += min(hits, 6)
        scores[key] = sc

    best_key, best_score = max(scores.items(), key=lambda kv: kv[1])
    if best_score < 3:
        return "general"
    return best_key


def clean_display_name(raw: str) -> str:
    # Only strip leading 2-digit index ("01_") or 6-digit YYMMDD prefix ("261216_"), keep 4-digit years like "2026-"
    s = re.sub(r"^(?:\d{2}|\d{6})[_\-\s·.]+", "", raw).strip()
    return s or raw


# ---------------------------------------------------------------------------
# 自动生成高颜值编辑部风 SVG 封面（纯标准库，让零图片笔记库同样惊艳）
# ---------------------------------------------------------------------------

def wrap_cjk(text: str, max_units: float = 9.0, max_lines: int = 2) -> List[str]:
    lines: List[str] = []
    cur = ""
    units = 0.0
    for ch in text:
        w = 1.0 if ord(ch) > 127 else 0.56
        if units + w > max_units and cur:
            lines.append(cur)
            if len(lines) >= max_lines:
                lines[-1] = lines[-1][:-1] + "…"
                return lines
            cur = ch
            units = w
        else:
            cur += ch
            units += w
    if cur:
        lines.append(cur)
    # Avoid ugly 1-character orphan on the last line
    if len(lines) >= 2 and len(lines[-1]) == 1 and len(lines[-2]) >= 4:
        lines[-1] = lines[-2][-1] + lines[-1]
        lines[-2] = lines[-2][:-1]
    return lines[:max_lines]


def make_rail_svg(
    title: str,
    badge: str,
    sub: str,
    palette_idx: int,
    motif_idx: int,
) -> str:
    p = PALETTES[palette_idx % len(PALETTES)]
    gid = f"g{palette_idx}_{motif_idx}"
    esc_badge = html.escape(badge[:14])
    esc_sub = html.escape(sub[:20])
    lines = wrap_cjk(title, max_units=8.5, max_lines=2)

    motifs = [
        # 0: Concentric editorial rings
        f"""<circle cx="332" cy="48" r="88" fill="none" stroke="{p['accent']}" stroke-opacity="0.16" stroke-width="1.5"/>
            <circle cx="332" cy="48" r="56" fill="none" stroke="{p['accent']}" stroke-opacity="0.24" stroke-width="1.5"/>
            <circle cx="332" cy="48" r="24" fill="{p['accent']}" fill-opacity="0.14"/>""",
        # 1: Layered soft waves / topo curves
        f"""<path d="M210 212 Q285 110 400 130 L400 212 Z" fill="{p['accent']}" fill-opacity="0.12"/>
            <path d="M245 212 Q315 135 400 155" fill="none" stroke="{p['accent']}" stroke-opacity="0.28" stroke-width="1.8"/>
            <path d="M275 212 Q335 158 400 176" fill="none" stroke="{p['accent']}" stroke-opacity="0.20" stroke-width="1.4"/>""",
        # 2: Minimal stacked cards / books
        f"""<rect x="278" y="34" width="66" height="92" rx="10" transform="rotate(9 311 80)" fill="{p['accent']}" fill-opacity="0.13"/>
            <rect x="302" y="48" width="66" height="92" rx="10" transform="rotate(-6 335 94)" fill="white" fill-opacity="0.55" stroke="{p['accent']}" stroke-opacity="0.25"/>
            <line x1="316" y1="78" x2="352" y2="74" stroke="{p['accent']}" stroke-opacity="0.45" stroke-width="2" stroke-linecap="round"/>
            <line x1="318" y1="92" x2="344" y2="89" stroke="{p['accent']}" stroke-opacity="0.30" stroke-width="2" stroke-linecap="round"/>""",
        # 3: Subtle editorial grid + dot cluster
        f"""<g stroke="{p['accent']}" stroke-opacity="0.15" stroke-width="1">
              <line x1="260" y1="0" x2="260" y2="212"/><line x1="305" y1="0" x2="305" y2="212"/><line x1="350" y1="0" x2="350" y2="212"/>
              <line x1="220" y1="54" x2="400" y2="54"/><line x1="220" y1="108" x2="400" y2="108"/><line x1="220" y1="162" x2="400" y2="162"/>
            </g>
            <circle cx="305" cy="108" r="6" fill="{p['accent']}" fill-opacity="0.45"/>
            <circle cx="350" cy="54" r="4" fill="{p['accent']}" fill-opacity="0.30"/>""",
        # 4: Minimal arch frame
        f"""<path d="M278 212 V96 A52 52 0 0 1 382 96 V212" fill="{p['accent']}" fill-opacity="0.11" stroke="{p['accent']}" stroke-opacity="0.22" stroke-width="1.5"/>
            <circle cx="330" cy="86" r="16" fill="white" fill-opacity="0.58"/>""",
    ]
    motif = motifs[motif_idx % len(motifs)]

    title_svg = ""
    base_y = 114 if len(lines) == 1 else 100
    for idx, ln in enumerate(lines):
        y = base_y + idx * 36
        title_svg += (
            f'<text x="26" y="{y}" font-family="-apple-system, BlinkMacSystemFont, PingFang SC, Microsoft YaHei, sans-serif" '
            f'font-size="27" font-weight="700" fill="{p["ink"]}" letter-spacing="-0.5">{html.escape(ln)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 212" width="400" height="212" data-generated-by="lazy-home">
  <defs>
    <linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{p['bg1']}"/>
      <stop offset="100%" stop-color="{p['bg2']}"/>
    </linearGradient>
  </defs>
  <rect width="400" height="212" fill="url(#{gid})"/>
  {motif}
  <rect x="26" y="24" width="{max(64, int(len(esc_badge) * 11 + 26))}" height="24" rx="12" fill="white" fill-opacity="0.72"/>
  <text x="39" y="40" font-family="-apple-system, BlinkMacSystemFont, PingFang SC, sans-serif" font-size="11.5" font-weight="600" fill="{p['accent']}">{esc_badge}</text>
  {title_svg}
  <text x="26" y="182" font-family="-apple-system, BlinkMacSystemFont, PingFang SC, sans-serif" font-size="13" font-weight="500" fill="{p['ink']}" fill-opacity="0.62">{esc_sub}</text>
</svg>
"""


def make_shelf_svg(
    title: str,
    top_tag: str,
    bottom_meta: str,
    style_kind: str,
    palette_idx: int,
) -> str:
    p = PALETTES[palette_idx % len(PALETTES)]
    gid = f"s{palette_idx}_{abs(hash(title)) % 9999}"
    lines = wrap_cjk(title, max_units=7.2, max_lines=3)
    esc_tag = html.escape(top_tag[:18])
    esc_bot = html.escape(bottom_meta[:18])

    if style_kind == "book":
        # Book / film poster with spine crease and warm medallion
        decor = f"""
          <rect x="0" y="0" width="16" height="348" fill="{p['accent']}" fill-opacity="0.16"/>
          <line x1="16" y1="0" x2="16" y2="348" stroke="{p['ink']}" stroke-opacity="0.10" stroke-width="1"/>
          <circle cx="222" cy="252" r="78" fill="white" fill-opacity="0.34"/>
          <circle cx="222" cy="252" r="46" fill="none" stroke="{p['accent']}" stroke-opacity="0.28" stroke-width="1.5"/>
          <path d="M36 62 H264" stroke="{p['ink']}" stroke-opacity="0.12" stroke-width="1"/>
        """
    elif style_kind == "study":
        # Clean textbook / exam sheet style with subtle dot grid & top accent bar
        decor = f"""
          <rect x="0" y="0" width="300" height="8" fill="{p['accent']}"/>
          <g fill="{p['accent']}" fill-opacity="0.16">
            <circle cx="230" cy="240" r="2.2"/><circle cx="250" cy="240" r="2.2"/><circle cx="270" cy="240" r="2.2"/>
            <circle cx="230" cy="260" r="2.2"/><circle cx="250" cy="260" r="2.2"/><circle cx="270" cy="260" r="2.2"/>
            <circle cx="230" cy="280" r="2.2"/><circle cx="250" cy="280" r="2.2"/><circle cx="270" cy="280" r="2.2"/>
          </g>
          <path d="M24 252 Q110 218 188 264 T280 242" fill="none" stroke="{p['accent']}" stroke-opacity="0.28" stroke-width="2"/>
          <rect x="24" y="294" width="252" height="1" fill="{p['ink']}" fill-opacity="0.10"/>
        """
    elif style_kind == "report":
        # Consulting whitepaper / executive brief cover
        decor = f"""
          <rect x="24" y="26" width="32" height="5" rx="2.5" fill="{p['accent']}"/>
          <polyline points="28,274 78,256 124,264 176,226 226,238 272,202" fill="none" stroke="{p['accent']}" stroke-opacity="0.35" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
          <circle cx="272" cy="202" r="4.5" fill="{p['accent']}"/>
          <rect x="24" y="294" width="252" height="1" fill="{p['ink']}" fill-opacity="0.10"/>
        """
    else:
        decor = f"""
          <circle cx="246" cy="64" r="64" fill="white" fill-opacity="0.36"/>
          <path d="M24 294 H276" stroke="{p['ink']}" stroke-opacity="0.12" stroke-width="1"/>
        """

    title_svg = ""
    start_y = 114 if len(lines) <= 2 else 104
    for i, ln in enumerate(lines):
        y = start_y + i * 38
        x = 34 if style_kind == "book" else 26
        title_svg += (
            f'<text x="{x}" y="{y}" font-family="-apple-system, BlinkMacSystemFont, PingFang SC, Microsoft YaHei, sans-serif" '
            f'font-size="28" font-weight="700" fill="{p["ink"]}" letter-spacing="-0.6">{html.escape(ln)}</text>'
        )

    tag_x = 34 if style_kind == "book" else 26
    tag_y = 48 if style_kind != "report" else 56
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 348" width="300" height="348" data-generated-by="lazy-home">
  <defs>
    <linearGradient id="{gid}" x1="0" y1="0" x2="0.8" y2="1">
      <stop offset="0%" stop-color="{p['bg1']}"/>
      <stop offset="100%" stop-color="{p['bg2']}"/>
    </linearGradient>
  </defs>
  <rect width="300" height="348" fill="url(#{gid})"/>
  {decor}
  <text x="{tag_x}" y="{tag_y}" font-family="-apple-system, BlinkMacSystemFont, PingFang SC, sans-serif" font-size="13" font-weight="650" fill="{p['accent']}" letter-spacing="0.6">{esc_tag}</text>
  {title_svg}
  <text x="{tag_x}" y="322" font-family="-apple-system, BlinkMacSystemFont, PingFang SC, sans-serif" font-size="13" font-weight="500" fill="{p['ink']}" fill-opacity="0.66">{esc_bot}</text>
</svg>
"""


# ---------------------------------------------------------------------------
# 智能板块聚类（兼容深层目录 / 一级目录 / 完全扁平库）
# ---------------------------------------------------------------------------

@dataclass
class RailCard:
    key: str  # stable across changes in activity order and representative notes
    title: str
    target_rel: str  # note rel_path without .md
    subtitle: str
    badge: str
    image_rel: Optional[str] = None
    note_count: int = 0
    latest_note: str = ""


def build_rail_cards(notes: List[NoteInfo], archetype: str, limit: Optional[int] = 4) -> List[RailCard]:
    # Prefer active (non-archive / non-system) notes when available
    active_notes = [n for n in notes if not is_archive_or_system(n.folder_parts)]
    pool = active_notes if len(active_notes) >= 4 else notes

    by_top: Dict[str, List[NoteInfo]] = defaultdict(list)
    root_notes: List[NoteInfo] = []
    for n in pool:
        if n.folder_parts:
            by_top[n.folder_parts[0]].append(n)
        else:
            root_notes.append(n)

    groups: Dict[str, List[NoteInfo]] = {}
    group_type = "folder"
    if len(by_top) >= 3:
        # Check if any top folder is a dedicated active "project/drafts container" with >=3 subfolders
        project_container = None
        if archetype == "work":
            for k, ns in by_top.items():
                subs = {n.folder_parts[1] for n in ns if len(n.folder_parts) >= 2}
                if len(subs) >= 3 and any(w in k.lower() for w in ("项目", "课题", "产品", "进行中")):
                    project_container = k
                    break
        if project_container:
            for n in by_top[project_container]:
                sub_key = "/".join(n.folder_parts[:2])
                groups.setdefault(sub_key, []).append(n)
        else:
            groups = dict(by_top)
    elif len(by_top) in (1, 2):
        for k, ns in by_top.items():
            subs = defaultdict(list)
            for n in ns:
                if len(n.folder_parts) >= 2:
                    subs[n.folder_parts[1]].append(n)
            if len(subs) >= 2:
                for sk, sns in subs.items():
                    groups[f"{k}/{sk}"] = sns
            else:
                groups[k] = ns
        if root_notes:
            groups[""] = root_notes
    else:
        tag_groups: Dict[str, List[NoteInfo]] = defaultdict(list)
        for n in pool:
            if n.tags:
                tag_groups[n.tags[0]].append(n)
        if len(tag_groups) >= 2:
            groups = dict(tag_groups)
            group_type = "tag"
        else:
            cards: List[RailCard] = []
            for n in pool[:limit]:
                cards.append(
                    RailCard(
                        key="note:" + n.rel_path,
                        title=clean_display_name(n.title),
                        target_rel=n.rel_path[:-3],
                        subtitle=n.subtitle_meta or n.excerpt or "最近活跃笔记",
                        badge=n.tags[0] if n.tags else "置顶",
                        image_rel=n.first_image,
                        note_count=1,
                        latest_note=clean_display_name(n.title)[:15],
                    )
                )
            return cards

    # Rank by recent activity first (notes edited in last 14 days), then freshness & count
    now_ts = datetime.now().timestamp()
    ranked = sorted(
        groups.items(),
        key=lambda kv: (
            sum(1 for n in kv[1] if now_ts - n.mtime < 14 * 86400) > 0,
            max(n.mtime for n in kv[1]),
            len(kv[1]),
        ),
        reverse=True,
    )

    cards = []
    for raw_name, g_notes in ranked[:limit]:
        g_notes.sort(key=lambda n: n.mtime, reverse=True)
        # Prefer an index/overview/README note as click target, else newest note
        target = g_notes[0]
        for cand in g_notes:
            if any(w in cand.path.stem.lower() for w in ("index", "总览", "目录", "概览", "计划", "readme", "看板")):
                target = cand
                break

        pending = sum(len(n.tasks) for n in g_notes)
        real_img = next((n.first_image for n in g_notes if n.first_image), None)
        label = raw_name.split("/")[-1] if group_type == "folder" else raw_name
        display = clean_display_name(label) or "随手记"
        sub_parts = [f"{len(g_notes)} 篇笔记"]
        if pending:
            sub_parts.append(f"{pending} 项待办")
        elif target.status:
            sub_parts.append(target.status)
        else:
            sub_parts.append(f"更新 {datetime.fromtimestamp(g_notes[0].mtime).strftime('%m/%d')}")

        badge = f"{len(g_notes)} 篇"
        if archetype == "study":
            badge = f"专题 · {len(g_notes)}篇"
        elif archetype == "reading":
            badge = f"合集 · {len(g_notes)}篇"
        elif archetype == "work":
            badge = target.status[:8] if target.status else f"推进中 · {len(g_notes)}篇"

        cards.append(
            RailCard(
                key=f"{group_type}:{raw_name}",
                title=display,
                target_rel=target.rel_path[:-3],
                subtitle=" · ".join(sub_parts),
                badge=badge,
                image_rel=real_img,
                note_count=len(g_notes),
            )
        )
        # Store representative newest note title in cover subtext so SVG & card bottom don't repeat
        cards[-1].latest_note = clean_display_name(g_notes[0].title)[:15]
    counts = Counter(c.title for c in cards)
    for c in cards:
        if counts[c.title] > 1:
            c.title = c.key.partition(":")[2] or "随手记"
    return cards


def pick_shelf_notes(notes: List[NoteInfo], archetype: str, limit: int = 6) -> List[NoteInfo]:
    active_notes = [
        n for n in notes
        if not is_archive_or_system(n.folder_parts)
        and not any(h in n.path.stem.lower() for h in LOW_SIGNAL_NOTE_HINTS)
    ]
    pool = active_notes if len(active_notes) >= limit else notes

    # Score notes for bottom visual gallery (recent + real cover + substantial content)
    now_ts = datetime.now().timestamp()

    def score(n: NoteInfo) -> Tuple[int, float]:
        s = 0
        if n.first_image:
            s += 35
        if n.rating:
            s += 30
        if now_ts - n.mtime < 30 * 86400:
            s += 25
        if n.word_count >= 150:
            s += 15
        if n.path.stem.lower() == "index":
            s += 18
        if archetype == "reading" and any(k in n.rel_path for k in ("书", "影", "电影", "心情", "读")):
            s += 25
        if archetype == "study" and any(k in n.rel_path for k in ("试卷", "真题", "错题", "论文", "公式", "重点")):
            s += 25
        if archetype == "work" and any(k in n.rel_path for k in ("复盘", "周报", "prd", "PRD", "方案", "架构", "总结", "published", "drafts")):
            s += 20
        if any(k in n.path.stem.lower() for k in ("todo", "待办清单", "待办汇总", "书单与清单")):
            s -= 35
        return (s, n.mtime)

    ranked = sorted(pool, key=score, reverse=True)
    picked: List[NoteInfo] = []
    seen_folders: Counter = Counter()
    for n in ranked:
        # Diversify by leaf project folder so one folder doesn't occupy multiple slots
        fk = "/".join(n.folder_parts[:3]) if n.folder_parts else "__root__"
        if len(pool) > limit and seen_folders[fk] >= 1 and len(picked) < limit - 1:
            continue
        picked.append(n)
        seen_folders[fk] += 1
        if len(picked) >= limit:
            break
    if len(picked) < min(limit, len(pool)):
        for n in ranked:
            if n not in picked:
                picked.append(n)
                if len(picked) >= limit:
                    break
    return picked


def collect_todos(notes: List[NoteInfo], limit: int = 7) -> Tuple[List[TaskItem], int]:
    all_tasks: List[TaskItem] = []
    for n in notes:
        all_tasks.extend(n.tasks)
    total = len(all_tasks)
    # Sort: dedicated todo files first, then newest note mtime
    all_tasks.sort(key=lambda t: (t.from_dedicated, t.mtime), reverse=True)
    return all_tasks[:limit], total


# ---------------------------------------------------------------------------
# 预调高颜值 CSS（局部作用域 .lazy-home，零污染，明暗双模式，响应式）
# ---------------------------------------------------------------------------

LAZY_HOME_CSS = r"""/* lazy-home.css — 0 插件 Obsidian 可视化工作台样式（仅作用于 cssclasses: [lazy-home]） */
.markdown-preview-view.lazy-home {
  --ink: #1f2328;
  --quiet: #6e7276;
  --stroke: rgba(45, 38, 28, 0.11);
  --wash: #f5f4f0;
  --paper: var(--background-primary);
  --accent: #45826d;
  --warm: #c97c36;
  --slate: #5c7fa8;
  --plum: #a86580;
  --font-text: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
  --link-color: var(--ink);
  --link-unresolved-color: var(--quiet);
  --link-decoration: none;
  --link-external-decoration: none;
  font: 14px/1.55 var(--font-text);
  color: var(--ink);
  container: lh / inline-size;
  padding: 0 !important;
}
.theme-dark .markdown-preview-view.lazy-home {
  --ink: #f3f0e8;
  --quiet: #aea9a0;
  --stroke: rgba(255, 255, 255, 0.11);
  --wash: rgba(245, 240, 232, 0.055);
  --card-bg: rgba(255, 255, 255, 0.042);
  --callout-blend-mode: normal;
  --checkbox-size: 13px;
  --checkbox-color: var(--accent);
  --checkbox-color-hover: var(--accent);
  --checkbox-border-color: var(--accent);
  --checkbox-border-color-hover: var(--accent);
  --checkbox-marker-color: var(--paper);
  --accent: #6dc0a4;
  --warm: #e6a865;
  --slate: #89aee0;
  --plum: #d48eaa;
}
.lazy-home.markdown-preview-view > .markdown-preview-sizer {
  margin: 0 auto !important;
  width: 92% !important;
  max-width: 1120px !important;
  padding: 26px 0 34px !important;
}
.lazy-home.markdown-preview-view :is(
  .metadata-container, .inline-title, .bases-header, .embed-title,
  .markdown-embed-link, .edit-block-button, .callout-icon,
  .collapse-indicator, .heading-collapse-indicator
) { display: none !important; }

.lazy-home.markdown-preview-view :is(p, ul, h1, h2, li, .callout, .callout-content, .bases-embed) {
  margin: 0 !important;
  padding: 0 !important;
}
.lazy-home.markdown-preview-view :is(.callout, .callout-content, .bases-embed) {
  background: none !important;
  border: 0 !important;
  box-shadow: none !important;
  max-height: none !important;
  overflow: visible;
  min-width: 0;
}
.lazy-home.markdown-preview-view .el-div:has(> .callout) {
  margin-block: 0 24px !important;
  overflow: visible;
}
.lazy-home.markdown-preview-view a,
.lazy-home.markdown-preview-view .internal-link {
  font-family: var(--font-text);
  text-decoration: none !important;
  color: var(--ink);
  background-image: none !important;
}
.lazy-home.markdown-preview-view a:hover,
.lazy-home.markdown-preview-view .internal-link:hover {
  color: var(--warm) !important;
}

/* Section Titles */
.lazy-home.markdown-preview-view :is(.callout-title, .callout-title-inner) {
  padding: 0 !important;
  margin: 0;
  font: 650 15.5px/24px var(--font-text);
  color: var(--ink);
  letter-spacing: 0.01em;
}
.lazy-home.markdown-preview-view .callout-title {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-bottom: 12px;
}
.lazy-home.markdown-preview-view .callout-title::before {
  content: "";
  display: block;
  width: 7px;
  height: 15px;
  border-radius: 2px;
  background: var(--accent);
}
.lazy-home.markdown-preview-view [data-callout="lh-rail"] > .callout-title::before { background: var(--warm); }
.lazy-home.markdown-preview-view [data-callout="lh-recent"] > .callout-title::before { background: var(--slate); }
.lazy-home.markdown-preview-view [data-callout="lh-shelf"] > .callout-title::before { background: var(--plum); }
.lazy-home.markdown-preview-view [data-callout="lh-shelf"] .callout-title em {
  font: 420 12px/1.2 var(--font-text);
  color: var(--quiet);
  font-style: normal;
  margin-left: 6px;
}
.lazy-home.markdown-preview-view :is(
  [data-callout="lh-header"], [data-callout="lh-rail"] .callout,
  [data-callout="lh-pair"], [data-callout="lh-card"]
) > .callout-title { display: none !important; }
.lazy-home.markdown-preview-view :is(
  [data-callout="lh-notice"], .el-div:has(> [data-callout="lh-notice"])
) { display: none !important; }

/* Header */
.lazy-home [data-callout="lh-header"] > .callout-content {
  display: grid;
  grid-template-columns: 1fr auto;
  align-items: center;
  row-gap: 4px;
}
.lazy-home [data-callout="lh-header"] p:first-child {
  font: 650 11px/1.4 var(--font-text);
  color: var(--quiet);
  letter-spacing: 0.12em;
}
.lazy-home [data-callout="lh-header"] p:first-child::before {
  content: "";
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--accent);
  margin-right: 8px;
  vertical-align: 0;
}
.lazy-home [data-callout="lh-header"] h1 {
  grid-row: 2;
  font: 760 31px/1.18 var(--font-text);
  color: var(--ink);
  letter-spacing: -0.9px;
}
.lazy-home [data-callout="lh-header"] p:last-child {
  grid-row: 1 / 3;
  grid-column: 2;
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
}
.lazy-home [data-callout="lh-header"] p:last-child code {
  font: 560 12.5px/1.4 var(--font-text) !important;
  padding: 6px 12px !important;
  border-radius: 9px !important;
  border: 1px solid var(--stroke);
  background: var(--wash) !important;
  color: var(--ink) !important;
}
.lazy-home [data-callout="lh-header"] p:last-child code:first-child {
  background: var(--ink) !important;
  color: var(--paper) !important;
  border-color: transparent;
}

/* Zone 1: Top Rail Cards */
.lazy-home [data-callout="lh-rail"] > .callout-content {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}
.lazy-home [data-callout="lh-rail"] > .callout-content:has(> .callout:only-child) {
  grid-template-columns: minmax(0, 1fr) !important;
  max-width: 520px;
}
.lazy-home [data-callout="lh-rail"] > .callout-content:has(> .callout:nth-child(2):last-child) {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.lazy-home [data-callout="lh-rail"]:has(> .callout-content > .callout:nth-child(5):last-child) > .callout-content {
  grid-template-columns: repeat(5, minmax(0, 1fr));
}
.lazy-home [data-callout="lh-rail"]:has(> .callout-content > .callout:nth-child(3):last-child) > .callout-content,
.lazy-home [data-callout="lh-rail"]:has(> .callout-content > .callout:nth-child(6):last-child) > .callout-content {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}
.lazy-home.markdown-preview-view [data-callout="lh-rail"] .callout {
  position: relative;
  border: 1px solid var(--stroke) !important;
  border-radius: 14px;
  overflow: hidden;
  background: var(--paper) !important;
  transition: transform 0.16s ease, box-shadow 0.16s ease;
}
.lazy-home.markdown-preview-view [data-callout="lh-rail"] .callout:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 18px rgba(40, 32, 20, 0.08) !important;
}
.lazy-home [data-callout="lh-rail"] p:first-child {
  aspect-ratio: 1.88;
  line-height: 0;
  overflow: hidden;
  background: var(--wash);
}
.lazy-home [data-callout="lh-rail"] :is(.internal-embed, img) {
  display: block;
  width: 100% !important;
  height: 100% !important;
  max-height: none !important;
  object-fit: cover !important;
  border-radius: 0 !important;
}
.lazy-home.markdown-preview-view [data-callout="lh-rail"] p:nth-child(2) {
  padding: 11px 14px 0 !important;
  font: 650 15.5px/22px var(--font-text);
}
.lazy-home [data-callout="lh-rail"] p:nth-child(2)::after {
  content: "↗";
  float: right;
  color: var(--quiet);
  font: 400 13px/22px var(--font-text);
}
.lazy-home [data-callout="lh-rail"] p a::after {
  content: "";
  position: absolute;
  inset: 0;
  z-index: 3;
}
.lazy-home.markdown-preview-view [data-callout="lh-rail"] p:last-child {
  padding: 3px 14px 13px !important;
  font: 12px/18px var(--font-text);
  color: var(--quiet);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* Zone 2: Pair (Todo + Native Bases Recent) */
.lazy-home [data-callout="lh-pair"] > .callout-content {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 34px;
}
.lazy-home [data-callout="lh-todo"] ul {
  list-style: none !important;
  padding-left: 0 !important;
}
.lazy-home [data-callout="lh-todo"] li {
  display: flex;
  align-items: center;
  gap: 9px;
  border-bottom: 1px solid var(--stroke);
  min-height: 33px !important;
  line-height: 32px;
  font: 440 13px/32px var(--font-text);
  list-style: none !important;
}
.lazy-home [data-callout="lh-todo"] .list-bullet { display: none !important; }
.lazy-home [data-callout="lh-todo"] .task-list-item-checkbox {
  width: 13px;
  height: 13px;
  border: 1.6px solid var(--accent);
  border-radius: 50%;
  margin: 0 1px 0 0 !important;
  flex-shrink: 0;
  cursor: pointer;
  inset: 0;
}
.lazy-home [data-callout="lh-todo"] input.task-list-item-checkbox:checked {
  background: var(--accent);
  border-color: var(--accent);
}
.lazy-home [data-callout="lh-todo"] li a.internal-link {
  flex: 1;
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  font-weight: 450;
}
.lazy-home [data-callout="lh-todo"] li em {
  margin-left: auto;
  flex-shrink: 0;
  font-style: normal;
  font-size: 11px;
  color: var(--quiet);
  background: var(--wash);
  padding: 1px 7px;
  border-radius: 6px;
  line-height: 20px;
  max-width: 110px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* Native Obsidian Bases Recent List */
.lazy-home [data-callout="lh-recent"] :is(.list-bullet, .bases-list-separator) { display: none !important; }
.lazy-home [data-callout="lh-recent"] .bases-embed .bases-view {
  border: 0;
  box-shadow: none;
  background: none;
}
.lazy-home [data-callout="lh-recent"] .bases-list-item {
  width: 100%;
  max-width: 100%;
  padding: 0 !important;
  margin: 0 !important;
}
.lazy-home [data-callout="lh-recent"] .bases-list-item-properties {
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  gap: 12px;
  height: 33px;
  line-height: 32px;
  border-bottom: 1px solid var(--stroke);
  font: 450 13px/32px var(--font-text);
}
.lazy-home [data-callout="lh-recent"] .bases-list-property:first-child {
  display: block;
  flex: 1 1 0;
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.lazy-home [data-callout="lh-recent"] .bases-list-property:first-child::before {
  content: "";
  display: inline-block;
  width: 9px;
  height: 12px;
  margin-right: 9px;
  border: 1.2px solid #96a2b0;
  border-radius: 2px;
  vertical-align: -1px;
}
.lazy-home [data-callout="lh-recent"] .bases-list-property:last-child {
  margin-left: auto;
  flex-shrink: 0;
  font: 11px/1.5 var(--font-text);
  font-variant-numeric: tabular-nums;
  color: var(--quiet);
  white-space: nowrap;
}
.lazy-home [data-callout="lh-recent"] .bases-list-property:last-child :is(span, div) {
  color: var(--quiet);
  font-size: 11px;
}

/* Zone 3: Bottom Gallery Shelf (6 columns) */
.lazy-home [data-callout="lh-shelf"] > .callout-content {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 14px;
}
.lazy-home [data-callout="lh-card"] {
  position: relative;
  transition: transform 0.16s ease;
}
.lazy-home [data-callout="lh-card"]:hover { transform: translateY(-3px); }
.lazy-home [data-callout="lh-card"] p:first-child {
  aspect-ratio: 0.86;
  overflow: hidden;
  border-radius: 11px;
  border: 1px solid var(--stroke);
  line-height: 0;
  background: var(--wash);
}
.lazy-home [data-callout="lh-card"] :is(.internal-embed, img) {
  display: block;
  width: 100% !important;
  height: 100% !important;
  max-height: none !important;
  object-fit: cover !important;
}
.lazy-home [data-callout="lh-card"] a::after {
  position: absolute;
  inset: 0;
  z-index: 3;
  content: "";
}
.lazy-home.markdown-preview-view [data-callout="lh-card"] p:nth-child(2) {
  font: 610 13.5px/1.45 var(--font-text);
  padding: 7px 0 2px !important;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.lazy-home.markdown-preview-view [data-callout="lh-card"] p:nth-child(3) {
  font: 430 11.5px/18px var(--font-text);
  color: var(--quiet);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.lazy-home [data-callout="lh-card"]:hover p:nth-child(2) a,
.lazy-home [data-callout="lh-rail"] .callout:hover p:nth-child(2) a {
  color: var(--warm) !important;
}

/* Zone 3B: Folder Quick-Jump Grid & Tag Pills (alternative bottom modules) */
.lazy-home.markdown-preview-view [data-callout="lh-folders"] > .callout-title::before { background: var(--plum); }
.lazy-home.markdown-preview-view [data-callout="lh-tags"] > .callout-title::before { background: var(--plum); }
.lazy-home.markdown-preview-view :is([data-callout="lh-folders"], [data-callout="lh-tags"]) .callout-title em {
  font: 420 12px/1.2 var(--font-text);
  color: var(--quiet);
  font-style: normal;
  margin-left: 6px;
}
.lazy-home [data-callout="lh-folders"] > .callout-content {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}
.lazy-home.markdown-preview-view [data-callout="lh-folder"] > .callout-title { display: none !important; }
.lazy-home.markdown-preview-view [data-callout="lh-folder"] {
  position: relative;
  padding: 13px 15px !important;
  border: 1px solid var(--stroke) !important;
  border-radius: 12px;
  background: var(--wash) !important;
  transition: transform 0.15s ease, border-color 0.15s ease;
}
.lazy-home.markdown-preview-view [data-callout="lh-folder"]:hover {
  transform: translateY(-2px);
  border-color: var(--accent) !important;
}
.lazy-home.markdown-preview-view [data-callout="lh-folder"] p:first-child {
  font: 640 14px/20px var(--font-text);
  margin-bottom: 3px !important;
}
.lazy-home [data-callout="lh-folder"] p:first-child::after {
  content: "↗";
  float: right;
  color: var(--quiet);
  font: 400 12px/20px var(--font-text);
}
.lazy-home [data-callout="lh-folder"] a::after {
  content: "";
  position: absolute;
  inset: 0;
  z-index: 2;
}
.lazy-home.markdown-preview-view [data-callout="lh-folder"] p:last-child {
  font: 430 12px/18px var(--font-text);
  color: var(--quiet);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.lazy-home [data-callout="lh-tags"] > .callout-content p {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.lazy-home [data-callout="lh-tags"] code {
  font: 520 12.5px/1.4 var(--font-text) !important;
  padding: 5px 12px !important;
  border-radius: 999px !important;
  background: var(--wash) !important;
  border: 1px solid var(--stroke);
  color: var(--ink) !important;
}

/* Dark Mode Refinements */
.theme-dark .lazy-home.markdown-preview-view .callout {
  mix-blend-mode: normal !important;
}
.theme-dark .lazy-home [data-callout="lh-header"] p:last-child code:first-child {
  background: var(--wash) !important;
  background: color-mix(in srgb, var(--accent) 22%, var(--paper)) !important;
  color: var(--ink) !important;
  border-color: color-mix(in srgb, var(--accent) 44%, transparent);
}
.theme-dark .lazy-home.markdown-preview-view [data-callout="lh-rail"] .callout {
  background: var(--card-bg) !important;
  transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease;
}
.theme-dark .lazy-home.markdown-preview-view [data-callout="lh-rail"] .callout:hover {
  box-shadow: 0 10px 26px rgba(0, 0, 0, 0.42) !important;
  border-color: rgba(255, 255, 255, 0.22) !important;
}
.theme-dark .lazy-home [data-callout="lh-recent"] .bases-list-property:first-child::before {
  border-color: rgba(174, 169, 160, 0.52);
}
.theme-dark .lazy-home :is([data-callout="lh-rail"], [data-callout="lh-card"]) :is(.internal-embed[src$=".svg" i] img, img[src*=".svg" i]) {
  filter: brightness(0.80) contrast(1.08) saturate(0.92);
}
.theme-dark .lazy-home [data-callout="lh-card"] p:first-child {
  transition: box-shadow 0.16s ease, border-color 0.16s ease;
}
.theme-dark .lazy-home [data-callout="lh-card"]:hover p:first-child {
  box-shadow: 0 10px 24px rgba(0, 0, 0, 0.44);
  border-color: rgba(255, 255, 255, 0.24);
}

/* Responsive */
@container lh (width < 920px) {
  .lazy-home [data-callout="lh-rail"] > .callout-content { grid-template-columns: repeat(2, minmax(0, 1fr)) !important; }
  .lazy-home [data-callout="lh-folders"] > .callout-content { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .lazy-home [data-callout="lh-pair"] > .callout-content { grid-template-columns: 1fr; gap: 20px; }
  .lazy-home [data-callout="lh-shelf"] > .callout-content { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .lazy-home [data-callout="lh-header"] > .callout-content { display: block; }
  .lazy-home [data-callout="lh-header"] h1 { margin: 5px 0 12px !important; font-size: 25px; }
}
@container lh (width < 560px) {
  .lazy-home [data-callout="lh-shelf"] > .callout-content { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
body:has(.workspace-leaf.mod-active .markdown-preview-view.lazy-home) .status-bar { display: none; }
"""


# ---------------------------------------------------------------------------
# 生成首页 Markdown + 封面 SVG + 安全启用 Bases & CSS
# ---------------------------------------------------------------------------

def safe_filename(prefix: str, label: str, svg: str) -> str:
    # Obsidian can cache images by path while the homepage is open.
    h = hashlib.sha256(svg.encode("utf-8")).hexdigest()[:12]
    clean = re.sub(r"[^\w\u4e00-\u9fff]+", "_", label).strip("_")[:14] or "card"
    return f"{prefix}_{clean}_{h}.svg"


def build_theme_css(theme_key: str) -> str:
    t = THEMES.get(theme_key, THEMES["editorial"])
    lt, dk = t["light"], t["dark"]
    css = LAZY_HOME_CSS
    css = css.replace("--wash: #f5f4f0;", f"--wash: {lt['wash']};")
    css = css.replace("--accent: #45826d;", f"--accent: {lt['accent']};")
    css = css.replace("--warm: #c97c36;", f"--warm: {lt['warm']};")
    css = css.replace("--slate: #5c7fa8;", f"--slate: {lt['slate']};")
    css = css.replace("--plum: #a86580;", f"--plum: {lt['plum']};")
    css = css.replace("--wash: rgba(245, 240, 232, 0.055);", f"--wash: {dk['wash']};")
    css = css.replace("--accent: #6dc0a4;", f"--accent: {dk['accent']};")
    css = css.replace("--warm: #e6a865;", f"--warm: {dk['warm']};")
    css = css.replace("--slate: #89aee0;", f"--slate: {dk['slate']};")
    css = css.replace("--plum: #d48eaa;", f"--plum: {dk['plum']};")
    return css


GENERATED_CSS_MARKER = "/* lazy-home.css — 0 插件 Obsidian 可视化工作台样式"
GENERATED_SVG_MARKER = 'data-generated-by="lazy-home"'
_LEGACY_SVG_NAME_RE = re.compile(r"^(rail|shelf)_.+_[0-9a-f]{12}\.svg$")


def _ensure_within_vault(vault: Path, target: Path, label: str) -> None:
    """Reject paths or symlinks that resolve outside the target vault directory."""
    vault_root = vault.resolve()
    # Walk ancestors from target up to vault so even non-existent leaves are checked
    cur = target
    while True:
        if cur.is_symlink():
            resolved = cur.resolve()
            if os.path.commonpath([str(vault_root), str(resolved)]) != str(vault_root):
                raise ValueError(f"路径指向库外位置，已中止写入：{label}")
        if cur == vault or cur.parent == cur:
            break
        cur = cur.parent
    resolved_target = target.resolve()
    if os.path.commonpath([str(vault_root), str(resolved_target)]) != str(vault_root):
        raise ValueError(f"路径超出笔记库边界，已中止写入：{label}")


def _atomic_write_text(path: Path, content: str) -> None:
    """Write UTF-8 text via a sibling temp file and atomic os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.replace(tmp_path, path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def _is_generated_home(path: Path) -> bool:
    """Return True only when an existing homepage was created by obsidian-home."""
    if not path.is_file():
        return False
    try:
        head = path.read_text(encoding="utf-8", errors="ignore")[:1000]
    except OSError:
        return False
    m = re.match(r"^---\s*\n(.*?)\n---", head, flags=re.S)
    if not m:
        return False
    fm = m.group(1)
    return "generated_by: lazy-home" in fm and "cssclasses: [lazy-home]" in fm


def _is_generated_css(path: Path) -> bool:
    """Return True only when an existing lazy-home.css snippet belongs to obsidian-home."""
    if not path.is_file():
        return False
    try:
        head = path.read_text(encoding="utf-8", errors="ignore")[:256]
    except OSError:
        return False
    return head.lstrip().startswith(GENERATED_CSS_MARKER)


def _is_generated_svg(path: Path) -> bool:
    """Return True only for SVGs generated by obsidian-home (never user drawings)."""
    if path.is_symlink() or not path.is_file():
        return False
    try:
        head = path.read_text(encoding="utf-8", errors="ignore")[:320]
    except OSError:
        return False
    if GENERATED_SVG_MARKER in head:
        return True
    if _LEGACY_SVG_NAME_RE.match(path.name) and (
        'viewBox="0 0 400 212"' in head or 'viewBox="0 0 300 348"' in head
    ):
        return True
    return False


def _load_obsidian_json(path: Path, allowed_types: Tuple[type, ...], label: str) -> Optional[object]:
    """Read an Obsidian JSON file strictly; abort rather than wiping malformed configs."""
    if not path.exists():
        return None
    if not path.is_file():
        raise ValueError(f"配置文件不是普通文件，已中止写入并保留原样：{label}")
    try:
        raw = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError(f"无法读取配置文件，已中止写入并保留原件：{label}") from exc
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"配置文件 JSON 损坏，已中止写入并保留原件：{label}") from exc
    if not isinstance(data, allowed_types):
        raise ValueError(f"配置文件结构异常，已中止写入并保留原件：{label}")
    return data


def validate_vault_safety(vault: Path, pin_home: bool = False) -> None:
    """Preflight ownership, path boundary, and config integrity before writing anything."""
    home_path = vault / HOME_FILENAME
    asset_dir = vault / ASSET_REL_DIR
    ob_dir = vault / ".obsidian"
    css_path = ob_dir / "snippets" / f"{CSS_SNIPPET_NAME}.css"
    cp_path = ob_dir / "core-plugins.json"
    ap_path = ob_dir / "appearance.json"
    pref_path = ob_dir / "lazy-home.json"
    ws_path = ob_dir / "workspace.json"

    for p, label in (
        (home_path, HOME_FILENAME),
        (asset_dir, ASSET_REL_DIR.as_posix()),
        (css_path, f".obsidian/snippets/{CSS_SNIPPET_NAME}.css"),
        (cp_path, ".obsidian/core-plugins.json"),
        (ap_path, ".obsidian/appearance.json"),
        (pref_path, ".obsidian/lazy-home.json"),
    ):
        _ensure_within_vault(vault, p, label)
    if pin_home:
        _ensure_within_vault(vault, ws_path, ".obsidian/workspace.json")

    if home_path.exists() and not _is_generated_home(home_path):
        raise FileExistsError(
            f"检测到已存在非本工具生成的同名文件：{HOME_FILENAME}。"
            "为保护原内容已停止写入，请先重命名或移走后再试。"
        )
    if css_path.exists() and not _is_generated_css(css_path):
        raise FileExistsError(
            f"检测到已存在非本工具生成的同名样式：.obsidian/snippets/{CSS_SNIPPET_NAME}.css。"
            "为保护你的自定义样式已停止写入，请先备份或重命名后再试。"
        )

    _load_obsidian_json(cp_path, (dict, list), ".obsidian/core-plugins.json")
    ap_data = _load_obsidian_json(ap_path, (dict,), ".obsidian/appearance.json")
    if isinstance(ap_data, dict):
        enabled = ap_data.get("enabledCssSnippets")
        if enabled is not None and not isinstance(enabled, list):
            raise ValueError("配置文件 enabledCssSnippets 结构异常，已中止写入并保留原件：.obsidian/appearance.json")
    if pin_home:
        _load_obsidian_json(ws_path, (dict,), ".obsidian/workspace.json")


def ensure_obsidian_config(vault: Path, theme_key: str = "editorial") -> None:
    ob_dir = vault / ".obsidian"
    snippets_dir = ob_dir / "snippets"
    css_path = snippets_dir / f"{CSS_SNIPPET_NAME}.css"
    cp_path = ob_dir / "core-plugins.json"
    ap_path = ob_dir / "appearance.json"

    _ensure_within_vault(vault, css_path, f".obsidian/snippets/{CSS_SNIPPET_NAME}.css")
    _ensure_within_vault(vault, cp_path, ".obsidian/core-plugins.json")
    _ensure_within_vault(vault, ap_path, ".obsidian/appearance.json")

    if css_path.exists() and not _is_generated_css(css_path):
        raise FileExistsError(
            f"检测到已存在非本工具生成的同名样式：.obsidian/snippets/{CSS_SNIPPET_NAME}.css。"
        )

    # Read and validate both JSON configs before modifying any file
    cp_loaded = _load_obsidian_json(cp_path, (dict, list), ".obsidian/core-plugins.json")
    ap_loaded = _load_obsidian_json(ap_path, (dict,), ".obsidian/appearance.json")

    if cp_loaded is None:
        cp_out: object = {
            "file-explorer": True,
            "global-search": True,
            "switcher": True,
            "backlink": True,
            "page-preview": True,
            "command-palette": True,
            "bases": True,
        }
    elif isinstance(cp_loaded, dict):
        cp_out = dict(cp_loaded)
        cp_out["bases"] = True
    else:
        cp_out = list(cp_loaded)
        if "bases" not in cp_out:
            cp_out.append("bases")

    ap_out: Dict[str, object] = dict(ap_loaded) if isinstance(ap_loaded, dict) else {}
    enabled = ap_out.get("enabledCssSnippets")
    if enabled is None:
        enabled_list: List[object] = []
    elif isinstance(enabled, list):
        enabled_list = list(enabled)
    else:
        raise ValueError("配置文件 enabledCssSnippets 结构异常，已中止写入并保留原件：.obsidian/appearance.json")
    if CSS_SNIPPET_NAME not in enabled_list:
        enabled_list.append(CSS_SNIPPET_NAME)
    ap_out["enabledCssSnippets"] = enabled_list

    # Atomic writes after all validations succeed
    _atomic_write_text(css_path, build_theme_css(theme_key))
    _atomic_write_text(cp_path, json.dumps(cp_out, ensure_ascii=False, indent=2))
    _atomic_write_text(ap_path, json.dumps(ap_out, ensure_ascii=False, indent=2))


def pin_home_in_workspace(vault: Path) -> bool:
    """在不关闭用户原有标签的前提下，将首页以阅读模式 + 固定标签放到本库 .obsidian/workspace.json 最左侧。"""
    ws_path = vault / ".obsidian" / "workspace.json"
    _ensure_within_vault(vault, ws_path, ".obsidian/workspace.json")
    loaded = _load_obsidian_json(ws_path, (dict,), ".obsidian/workspace.json")
    ws: Dict[str, object] = dict(loaded) if isinstance(loaded, dict) else {}

    home_leaf = {
        "id": "lazy-home-pinned-leaf",
        "type": "leaf",
        "pinned": True,
        "state": {
            "type": "markdown",
            "state": {"file": HOME_FILENAME, "mode": "preview", "source": False},
            "pinned": True,
            "icon": "lucide-home",
            "title": Path(HOME_FILENAME).stem,
        },
    }

    def _find_first_tabs(node: object) -> Optional[dict]:
        if not isinstance(node, dict):
            return None
        if node.get("type") == "tabs" and isinstance(node.get("children"), list):
            return node
        children = node.get("children")
        if isinstance(children, list):
            for child in children:
                found = _find_first_tabs(child)
                if found is not None:
                    return found
        return None

    first_tabs = _find_first_tabs(ws.get("main"))
    if first_tabs is not None:
        tabs = [
            leaf for leaf in first_tabs["children"]
            if not (isinstance(leaf, dict) and leaf.get("state", {}).get("state", {}).get("file") == HOME_FILENAME)
        ]
        tabs.insert(0, home_leaf)
        first_tabs["children"] = tabs
        first_tabs["currentTab"] = 0
        ws["active"] = home_leaf["id"]
        _atomic_write_text(ws_path, json.dumps(ws, ensure_ascii=False, indent=2))
        return True

    # Fresh minimal workspace if none existed
    ws.setdefault("main", {
        "id": "lazy-home-main-split",
        "type": "split",
        "children": [
            {
                "id": "lazy-home-tabs",
                "type": "tabs",
                "children": [home_leaf],
                "currentTab": 0,
            }
        ],
        "direction": "vertical",
    })
    ws["active"] = home_leaf["id"]
    _atomic_write_text(ws_path, json.dumps(ws, ensure_ascii=False, indent=2))
    return True


def build_folder_cards(notes: List[NoteInfo], limit: int = 8) -> List[Tuple[str, str, str]]:
    """生成「全库板块快览」卡片数据：(显示名, 点击目标rel, 副标摘要)"""
    by_top: Dict[str, List[NoteInfo]] = defaultdict(list)
    for n in notes:
        if n.folder_parts:
            by_top[n.folder_parts[0]].append(n)
    ranked = sorted(
        by_top.items(),
        key=lambda kv: (not is_archive_or_system((kv[0],)), max(n.mtime for n in kv[1]), len(kv[1])),
        reverse=True,
    )
    out: List[Tuple[str, str, str]] = []
    for raw_name, g_notes in ranked[:limit]:
        g_notes.sort(key=lambda n: n.mtime, reverse=True)
        target = g_notes[0]
        for cand in g_notes:
            if any(w in cand.path.stem.lower() for w in ("index", "总览", "目录", "概览", "readme", "待办汇总")):
                target = cand
                break
        dt = datetime.fromtimestamp(g_notes[0].mtime).strftime("%m/%d")
        out.append((clean_display_name(raw_name), target.rel_path[:-3], f"{len(g_notes)} 篇 · 最近 {dt}"))
    return out


THEME_LABELS = {"editorial": "暖纸绿", "ink": "书房青黛", "studio": "冷灰蓝"}
THEME_DESCS = {
    "editorial": "温暖手账风",
    "ink": "沉静阅读感",
    "studio": "清爽工作台",
}
# Low-saturation 256-color codes that stay legible on both light & dark terminals
THEME_ANSI = {"editorial": "38;5;71", "ink": "38;5;67", "studio": "38;5;68"}


class _UI:
    """Gentle rounded-card terminal styling using Python stdlib only."""

    def __init__(self) -> None:
        self.color = self._init_color()

    @staticmethod
    def _init_color() -> bool:
        if hasattr(sys.stdout, "reconfigure"):
            try:
                sys.stdout.reconfigure(encoding="utf-8")
            except Exception:
                pass
        if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
            return False
        if os.name == "nt":
            try:
                import ctypes
                kernel32 = ctypes.windll.kernel32
                handle = kernel32.GetStdHandle(-11)
                mode = ctypes.c_uint32()
                if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                    kernel32.SetConsoleMode(handle, mode.value | 0x0004)
            except Exception:
                return False
        return True

    def paint(self, text: str, code: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.color else text

    def bold(self, text: str) -> str:
        return self.paint(text, "1")

    def dim(self, text: str) -> str:
        return self.paint(text, "38;5;244")

    def sage(self, text: str) -> str:
        return self.paint(text, "38;5;71")

    def warm(self, text: str) -> str:
        return self.paint(text, "38;5;173")

    def dot(self, theme_key: str) -> str:
        code = THEME_ANSI.get(theme_key, "38;5;71")
        return self.paint("●", code)

    def clear(self) -> None:
        if self.color:
            sys.stdout.write("\033[2J\033[H")
            sys.stdout.flush()

    def set_title(self, title: str) -> None:
        if self.color:
            sys.stdout.write(f"\033]0;{title}\007")
            sys.stdout.flush()

    def banner(self) -> None:
        bar = self.sage("╭─")
        pipe = self.sage("│")
        foot = self.sage("╰" + "─" * 44)
        print()
        print(f"  {bar} 🏡 {self.bold('Obsidian Home · 首页生成器')}")
        print(f"  {pipe}  {self.dim('0 插件，把你的笔记库变成专属工作台')}")
        print(f"  {foot}")
        print()

    def summary_card(
        self,
        vault_name: str,
        theme: str,
        shown: List[RailCard],
        first_run: bool,
        open_note: str = "",
    ) -> None:
        bar = self.sage("╭─")
        pipe = self.sage("│")
        foot = self.sage("╰" + "─" * 46)
        heading = "✨ 首页已经生成好啦！" if first_run else "✓ 已实时更新，切回 Obsidian 看一眼吧～"
        proj_line = " · ".join(c.title for c in shown) or "暂无"
        print(f"  {bar} {self.bold(heading)}")
        print(f"  {pipe}  📄 {vault_name} / {HOME_FILENAME}")
        print(f"  {pipe}  🎨 当前配色  {self.dot(theme)} {self.bold(THEME_LABELS[theme])}")
        print(f"  {pipe}  📌 顶部卡片  {proj_line}")
        print(f"  {foot}")
        if first_run:
            if open_note:
                print(f"  {self.dim(open_note)}")
            else:
                shortcut = "Ctrl+E" if os.name == "nt" else "⌘E"
                print(f"  {self.dim(f'💡 在 Obsidian 点「打开本地仓库」选择此文件夹，按 {shortcut} 切阅读视图（不要直接双击 .md）')}")

    def prompt(self, label: str) -> str:
        if label:
            print(f"  {label}")
        return input(f"  {self.sage('›')} ").strip()


def clean_dragged_path(raw: str) -> str:
    """Clean a folder path dragged into macOS Terminal or Windows cmd/PowerShell."""
    text = raw.strip()
    if not text:
        return ""
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"'):
        return text[1:-1].strip()
    if os.name == "nt":
        return text.strip("\"'").strip()
    try:
        parts = shlex.split(text)
        if len(parts) == 1:
            return parts[0].strip()
    except ValueError:
        pass
    return re.sub(r"\\([^/])", r"\1", text).strip()


def read_preferences(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"无法读取个性化设置，请检查 {path}") from exc
    if not isinstance(saved, dict):
        raise ValueError(f"个性化设置格式有误，请检查 {path}")
    keys = saved.get("projects", [])
    if not (isinstance(keys, list) and len(keys) <= 6
            and all(isinstance(k, str) for k in keys) and len(set(keys)) == len(keys)
            and isinstance(saved.get("theme", ""), str)):
        raise ValueError(f"个性化设置格式有误，请检查 {path}")
    return saved


def ask_adjustment(
    theme: str,
    shown: List[RailCard],
    candidates: List[RailCard],
    ui: Optional[_UI] = None,
    allow_switch: bool = False,
) -> Optional[Tuple[str, object]]:
    """Return one changed preference, ("switch", path), or None to finish."""
    ui = ui or _UI()
    while True:
        print()
        print(
            f"  {ui.bold('[1]')} 🎨 换颜色    "
            f"{ui.bold('[2]')} 📌 调项目    "
            f"{ui.dim('[回车] 直接完成')}"
        )
        if allow_switch:
            print(f"  {ui.dim('↳ 也可以直接把下一个笔记库文件夹拖进来继续生成')}")
        action = ui.prompt("")
        if not action:
            return None
        if action == "1":
            colors = dict(enumerate(THEME_LABELS, 1))
            print()
            print(f"  {ui.bold('选一套喜欢的配色：')}")
            for i, key in colors.items():
                mark = f"  {ui.sage('✓ 当前')}" if key == theme else ""
                print(
                    f"    {ui.bold(f'[{i}]')} {ui.dot(key)} {THEME_LABELS[key]:　<4}"
                    f"  {ui.dim(THEME_DESCS[key])}{mark}"
                )
            value = ui.prompt(ui.dim("输入 1–3 立即换色，0 恢复默认，回车返回"))
            if value == "0":
                return "theme", None
            if value in ("1", "2", "3"):
                return "theme", colors[int(value)]
            if value:
                print(f"  {ui.warm('请输入 1、2 或 3 哦，输入 0 可恢复默认配色。')}")
        elif action == "2":
            if not candidates:
                print(f"  {ui.warm('这个库里还没有可选的项目笔记。')}")
                continue
            current = {c.key for c in shown}
            print()
            print(f"  {ui.bold('挑你想放在最上面的项目（最多 6 个）：')}")
            for i, card in enumerate(candidates, 1):
                mark = f"  {ui.sage('✓')}" if card.key in current else ""
                print(f"    {ui.bold(f'{i:>2}')}  {card.title}{mark}")
            value = ui.prompt(ui.dim("按顺序输入编号并用空格隔开（如 3 1）；0 恢复默认，回车返回"))
            if value == "0":
                return "projects", None
            if value:
                numbers = re.split(r"[，,、\s]+", value)
                choices = {str(i): c.key for i, c in enumerate(candidates, 1)}
                if (len(numbers) <= 6 and len(set(numbers)) == len(numbers)
                        and all(n in choices for n in numbers)):
                    return "projects", [choices[n] for n in numbers]
                print(f"  {ui.warm('请输入上面列表里的编号，不要重复哦。')}")
                continue
        else:
            if allow_switch:
                cand_path = clean_dragged_path(action)
                if cand_path and Path(cand_path).expanduser().is_dir():
                    return "switch", cand_path
                print(f"  {ui.warm('输入 1 换颜色、2 调项目，直接拖入下一个文件夹，或回车结束就好～')}")
            else:
                print(f"  {ui.warm('输入 1 换颜色、2 调项目，或直接回车结束就好～')}")


def _norm_vault_path(p: Path) -> str:
    resolved = str(p.expanduser().resolve())
    return os.path.normcase(resolved) if os.name == "nt" else resolved


def ensure_fresh_reading_workspace(vault: Path) -> bool:
    """For a brand-new vault with no workspace.json yet, pre-open the homepage in Reading View."""
    obs_dir = vault / ".obsidian"
    ws_path = obs_dir / "workspace.json"
    if ws_path.exists():
        return False
    obs_dir.mkdir(parents=True, exist_ok=True)
    ws = {
        "main": {
            "id": "lh-main-split",
            "type": "split",
            "children": [
                {
                    "id": "lh-main-tabs",
                    "type": "tabs",
                    "children": [
                        {
                            "id": "lh-home-leaf",
                            "type": "leaf",
                            "pinned": True,
                            "state": {
                                "type": "markdown",
                                "state": {
                                    "file": HOME_FILENAME,
                                    "mode": "preview",
                                    "source": False,
                                },
                                "pinned": True,
                                "icon": "lucide-file",
                                "title": Path(HOME_FILENAME).stem,
                            },
                        }
                    ],
                }
            ],
            "direction": "vertical",
        },
        "left": {
            "id": "lh-left-split",
            "type": "split",
            "children": [
                {
                    "id": "lh-left-tabs",
                    "type": "tabs",
                    "children": [
                        {
                            "id": "lh-files-leaf",
                            "type": "leaf",
                            "state": {
                                "type": "file-explorer",
                                "state": {"sortOrder": "alphabetical"},
                                "icon": "lucide-folder-closed",
                                "title": "文件列表",
                            },
                        }
                    ],
                }
            ],
            "direction": "horizontal",
            "width": 260,
            "collapsed": True,
        },
        "right": {
            "id": "lh-right-split",
            "type": "split",
            "children": [],
            "direction": "horizontal",
            "width": 300,
            "collapsed": True,
        },
        "active": "lh-home-leaf",
        "lastOpenFiles": [HOME_FILENAME],
    }
    ws_path.write_text(json.dumps(ws, ensure_ascii=False, indent=2), encoding="utf-8")
    return True


def _obsidian_config_path() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "obsidian" / "obsidian.json"
    if os.name == "nt":
        return Path(os.environ.get("APPDATA", str(Path.home()))) / "obsidian" / "obsidian.json"
    return Path.home() / ".config" / "obsidian" / "obsidian.json"


def find_registered_obsidian_vault(vault: Path) -> Optional[str]:
    cfg_path = _obsidian_config_path()
    if not cfg_path.is_file():
        return None
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    vaults = data.get("vaults") if isinstance(data, dict) else None
    if not isinstance(vaults, dict):
        return None
    target = _norm_vault_path(vault)
    for vid, entry in vaults.items():
        if isinstance(entry, dict) and isinstance(entry.get("path"), str):
            try:
                if _norm_vault_path(Path(entry["path"])) == target:
                    return str(vid)
            except OSError:
                continue
    return None


def _activate_mac_preview_process(app_bin: str, profile_dir: Path) -> bool:
    expected = f"{app_bin} --user-data-dir={profile_dir}"
    try:
        ps_out = subprocess.check_output(["/bin/ps", "ax", "-o", "pid=,command="], text=True)
    except (OSError, subprocess.SubprocessError):
        return False
    for line in ps_out.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) == 2 and parts[1] == expected:
            pid = parts[0]
            script = (
                'ObjC.import("AppKit"); '
                f'var app = $.NSRunningApplication.runningApplicationWithProcessIdentifier({pid}); '
                'if (app) app.activateWithOptions(3);'
            )
            subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", script],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    return False


def open_in_obsidian(vault: Path, home_path: Path) -> Tuple[bool, str]:
    """Open the generated vault homepage directly in Obsidian (Vault mode so CSS/Bases load)."""
    ensure_fresh_reading_workspace(vault)
    shortcut = "Ctrl+E" if os.name == "nt" else "⌘E"

    # Case 1: Vault is already registered in user's Obsidian -> open via official obsidian:// URI
    if find_registered_obsidian_vault(vault):
        uri = f"obsidian://open?path={quote(str(home_path.resolve()), safe='')}"
        try:
            if sys.platform == "darwin":
                subprocess.Popen(["/usr/bin/open", uri], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            elif os.name == "nt":
                os.startfile(uri)  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["xdg-open", uri], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True, f"🚀 已在 Obsidian 中自动打开「我的工作台首页」（如见蓝框按 {shortcut} 切阅读视图）"
        except OSError:
            pass

    # Case 2: Fresh folder not yet registered -> launch an isolated preview profile so CSS & Bases work immediately
    vault_id = hashlib.sha1(str(vault.resolve()).encode("utf-8")).hexdigest()[:16]
    ts_ms = int(datetime.now().timestamp() * 1000)

    if sys.platform == "darwin":
        app = next((p for p in (Path("/Applications/Obsidian.app"), Path.home() / "Applications/Obsidian.app")
                    if p.is_dir()), None)
        if app is not None:
            profile = Path.home() / "Library" / "Application Support" / "Obsidian-Home-Preview" / vault_id
            profile.mkdir(parents=True, exist_ok=True)
            (profile / "obsidian.json").write_text(
                json.dumps({"vaults": {vault_id: {"path": str(vault.resolve()), "ts": ts_ms, "open": True}}},
                           ensure_ascii=False),
                encoding="utf-8",
            )
            app_bin = str(app / "Contents" / "MacOS" / "Obsidian")
            if not _activate_mac_preview_process(app_bin, profile):
                subprocess.Popen(
                    ["/usr/bin/open", "-na", str(app), "--args", f"--user-data-dir={profile}"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            return True, "🚀 已自动打开 Obsidian 工作台（阅读视图 + 样式已就绪，左侧敲 1/2 可实时看变化）"

    elif os.name == "nt":
        local_app = Path(os.environ.get("LOCALAPPDATA", ""))
        exe = next((p for p in (local_app / "Programs" / "Obsidian" / "Obsidian.exe",
                                local_app / "Obsidian" / "Obsidian.exe") if p.is_file()), None)
        if exe is not None:
            profile = local_app / "Obsidian-Home-Preview" / vault_id
            profile.mkdir(parents=True, exist_ok=True)
            (profile / "obsidian.json").write_text(
                json.dumps({"vaults": {vault_id: {"path": str(vault.resolve()), "ts": ts_ms, "open": True}}},
                           ensure_ascii=False),
                encoding="utf-8",
            )
            subprocess.Popen([str(exe), f"--user-data-dir={profile}"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True, "🚀 已自动打开 Obsidian 工作台（阅读视图 + 样式已就绪，敲 1/2 可实时看变化）"

    return False, f"💡 请打开 Obsidian →「打开本地仓库」选择此文件夹（不要直接双击 .md，按 {shortcut} 切阅读视图）"


def generate_home(
    vault: Path,
    custom_title: Optional[str] = None,
    force_archetype: Optional[str] = None,
    theme_key: Optional[str] = None,
    rail_limit: Optional[int] = None,
    bottom_mode: str = "auto",
    pin_home: bool = False,
    interactive: bool = False,
    auto_open: bool = False,
    allow_switch: bool = False,
) -> Dict[str, object]:
    vault = vault.expanduser().resolve()
    if not vault.is_dir():
        raise FileNotFoundError(f"找不到目录：{vault}")

    validate_vault_safety(vault, pin_home=pin_home)
    path = vault / ".obsidian" / "lazy-home.json"
    prefs = read_preferences(path)
    notes, _ = scan_vault(vault)
    archetype = force_archetype if force_archetype in ARCHETYPES else detect_archetype(vault, notes)
    default_theme = {"reading": "ink", "work": "studio"}.get(archetype, "editorial")
    theme = theme_key or prefs.get("theme")
    projects = prefs.get("projects", []) if rail_limit is None else []
    limit = 4 if rail_limit is None else max(2, min(6, rail_limit))
    candidates = build_rail_cards(notes, archetype, None if interactive or projects else limit)
    by_key = {c.key: c for c in candidates}
    first_run = True
    pinned_ok = False
    open_note = ""
    ui = _UI() if interactive else None
    while True:
        chosen = theme if theme in THEMES else default_theme
        selected = [by_key[k] for k in projects if k in by_key]
        shown = selected or candidates[:limit]
        result = render_home(vault, notes, archetype, chosen, shown, custom_title,
                             bottom_mode, first_run)
        if first_run and pin_home:
            pinned_ok = pin_home_in_workspace(vault)
        result["pinned_in_workspace"] = pinned_ok
        if first_run and auto_open:
            _, open_note = open_in_obsidian(vault, Path(str(result["home"])))
        if not interactive:
            return result
        assert ui is not None
        if not first_run:
            _atomic_write_text(path, json.dumps(prefs, ensure_ascii=False, indent=2) + "\n")
        ui.clear()
        ui.banner()
        ui.summary_card(vault.name, chosen, shown, first_run, open_note=open_note)
        if first_run and len(selected) < len(projects):
            msg = "部分之前选过的项目已找不到，已自动跳过。" if selected else "之前选过的项目已找不到，暂时恢复自动展示。"
            print(f"  {ui.warm(msg)}")
        first_run = False
        try:
            change = ask_adjustment(chosen, shown, candidates, ui=ui, allow_switch=allow_switch)
        except (EOFError, KeyboardInterrupt):
            print()
            return result
        if change is None:
            print()
            print(f"  {ui.sage('🎉 搞定！你的偏好已经记住，下次打开会自动沿用～')}")
            print()
            return result
        key, value = change
        if key == "switch":
            result["_next_vault"] = value
            return result
        if value is None:
            prefs.pop(key, None)
        else:
            prefs[key] = value
        if key == "theme":
            theme = value
        else:
            projects = value or []


def render_home(vault: Path, notes: List[NoteInfo], archetype: str, chosen_theme: str,
                rail_cards: List[RailCard], custom_title: Optional[str], bottom_mode: str,
                first_run: bool) -> Dict[str, object]:
    global PALETTES
    spec = ARCHETYPES[archetype]
    PALETTES = THEMES[chosen_theme]["palettes"]

    # Decide bottom module smartly when bottom_mode == "auto"
    if bottom_mode == "auto":
        # Reading/study vaults shine with visual gallery; work/large vaults default to clean folder quick-jump
        if archetype in ("reading", "study"):
            chosen_bottom = "gallery"
        else:
            chosen_bottom = "folders" if len({n.folder_parts[0] for n in notes if n.folder_parts}) >= 3 else "gallery"
    else:
        chosen_bottom = bottom_mode

    # Clean up old generated covers only (never delete user-owned SVGs)
    asset_dir = vault / ASSET_REL_DIR
    asset_dir.mkdir(parents=True, exist_ok=True)
    if first_run:
        for old_svg in asset_dir.glob("*.svg"):
            if _is_generated_svg(old_svg):
                old_svg.unlink(missing_ok=True)

    todo_items, total_todos = collect_todos(notes, limit=7)
    shelf_notes = pick_shelf_notes(notes, archetype, limit=6) if chosen_bottom == "gallery" else []
    folder_cards = build_folder_cards(notes, limit=8) if chosen_bottom == "folders" else []

    # Top folders count
    folders = {n.folder_parts[0] for n in notes if n.folder_parts}
    title = custom_title or spec["default_title"]

    # Build Markdown lines
    md: List[str] = [
        "---",
        "cssclasses: [lazy-home]",
        f"generated_by: lazy-home",
        f"archetype: {archetype}",
        f"updated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "---",
        "",
        "> [!lh-notice] 💡 如果你看到的是蓝色方块而不是卡片工作台",
        "> 请在 Obsidian 中用「打开本地仓库」选择整个文件夹（不要直接双击本文件），然后点右上角书本图标（⌘E / Ctrl+E）切到阅读视图。",
        "",
        "> [!lh-header] ",
        f"> {spec['eyebrow']}",
        ">",
        f"> # {title}",
        ">",
        f"> `共 {len(notes)} 篇笔记`　`{len(folders) or 1} 个板块`　`{total_todos} 项待办`",
        "",
    ]

    # Zone 1: Top Rail
    if rail_cards:
        md.append(f"> [!lh-rail] {spec['rail_title']}")
        for idx, card in enumerate(rail_cards):
            img_ref = card.image_rel
            if not img_ref:
                svg_content = make_rail_svg(
                    title=card.title,
                    badge=card.badge,
                    sub=(f"最近 · {card.latest_note}" if card.latest_note else card.subtitle),
                    palette_idx=idx,
                    motif_idx=idx,
                )
                svg_name = safe_filename("rail", card.title, svg_content)
                if not (asset_dir / svg_name).exists():
                    _atomic_write_text(asset_dir / svg_name, svg_content)
                img_ref = (ASSET_REL_DIR / svg_name).as_posix()
            md.extend([
                f"> > [!lh-item-{idx}]",
                f"> > {format_img_embed(img_ref)}",
                "> >",
                f"> > [[{card.target_rel}|{card.title}]]",
                "> >",
                f"> > {card.subtitle}",
                ">",
            ])
        md.append("")

    # Zone 2: Todo + Native Bases Recent
    md.append("> [!lh-pair] ")
    md.append(f"> > [!lh-todo] {spec['todo_title']}")
    if todo_items:
        for t in todo_items:
            src_short = clean_display_name(t.note_title)[:10]
            md.append(f"> > - [ ] [[{t.note_rel}|{t.text}]] *{src_short}*")
    else:
        # Fallback if 0 checkboxes in the whole vault: show top tags / recent notes
        for n in notes[:7]:
            tag_label = f"#{n.tags[0]}" if n.tags else (clean_display_name(n.folder_parts[0]) if n.folder_parts else "笔记")
            md.append(f"> > - [ ] [[{n.rel_path[:-3]}|{clean_display_name(n.title)}]] *{tag_label}*")

    md.extend([
        ">",
        f"> > [!lh-recent] {spec['recent_title']}",
        "> > ```base",
        "> > filters:",
        "> >   and:",
        '> >     - file.ext == "md"',
        f'> >     - file.basename != "{Path(HOME_FILENAME).stem}"',
        f'> >     - file.path != "{HOME_FILENAME}"',
        "> > formulas:",
        "> >   title: 'link(file.path, file.basename)'",
        '> >   edited: \'file.mtime.format("MM/DD HH:mm")\'',
        "> > views:",
        "> >   - type: list",
        "> >     name: 最近编辑",
        "> >     limit: 7",
        "> >     order:",
        "> >       - formula.title",
        "> >       - formula.edited",
        "> >     sort:",
        "> >       - property: file.mtime",
        "> >         direction: DESC",
        "> > ```",
        "",
    ])

    # Clean display title for `index.md` using its parent folder name
    def nice_note_title(n: NoteInfo) -> str:
        if n.path.stem.lower() == "index" and n.folder_parts:
            return clean_display_name(n.folder_parts[-1])
        return clean_display_name(n.title)

    # Zone 3: Adaptive Bottom Module (gallery / folders / tags / none)
    if chosen_bottom == "gallery" and shelf_notes:
        md.append(f"> [!lh-shelf] {spec['shelf_title']}　*{spec['shelf_sub']}*")
        for idx, n in enumerate(shelf_notes):
            display_title = nice_note_title(n)
            folder_label = clean_display_name(n.folder_parts[-1]) if n.folder_parts else (n.tags[0] if n.tags else "精选")
            top_tag = folder_label
            if n.rating:
                top_tag = f"{folder_label} · ★ {n.rating}"
            bottom_line = n.subtitle_meta or n.excerpt or datetime.fromtimestamp(n.mtime).strftime("%Y/%m/%d")

            img_ref = n.first_image
            if not img_ref:
                svg_content = make_shelf_svg(
                    title=display_title,
                    top_tag=top_tag,
                    bottom_meta=bottom_line,
                    style_kind=spec["shelf_style"],
                    palette_idx=(idx + 1) % len(PALETTES),
                )
                svg_name = safe_filename("shelf", display_title, svg_content)
                if not (asset_dir / svg_name).exists():
                    _atomic_write_text(asset_dir / svg_name, svg_content)
                img_ref = (ASSET_REL_DIR / svg_name).as_posix()

            card_meta = f"★ {n.rating} · {folder_label}" if n.rating else (n.subtitle_meta or folder_label)
            md.extend([
                "> > [!lh-card]",
                f"> > {format_img_embed(img_ref)}",
                "> >",
                f"> > [[{n.rel_path[:-3]}|{display_title}]]",
                "> >",
                f"> > {card_meta}",
                ">",
            ])
    elif chosen_bottom == "folders" and folder_cards:
        md.append("> [!lh-folders] 全部板块快览　*点击直达目录入口，省去左侧翻文件夹*")
        for fname, ftarget, fsub in folder_cards:
            md.extend([
                "> > [!lh-folder]",
                f"> > [[{ftarget}|{fname}]]",
                "> >",
                f"> > {fsub}",
                ">",
            ])
    elif chosen_bottom == "tags":
        tag_counter: Counter = Counter()
        for n in notes:
            if not is_archive_or_system(n.folder_parts):
                for t in n.tags:
                    tag_counter[t] += 1
        top_tags = [f"`#{t} · {c}`" for t, c in tag_counter.most_common(12)]
        if top_tags:
            md.append("> [!lh-tags] 高频主题标签　*按活跃笔记出现次数*")
            md.append("> " + " ".join(top_tags))

    # Write homepage & obsidian config atomically
    home_path = vault / HOME_FILENAME
    _atomic_write_text(home_path, "\n".join(md).rstrip() + "\n")
    if first_run:
        ensure_obsidian_config(vault, chosen_theme)
    else:
        snippet = vault / ".obsidian" / "snippets" / f"{CSS_SNIPPET_NAME}.css"
        _atomic_write_text(snippet, build_theme_css(chosen_theme))

    real_img_used = sum(1 for c in rail_cards if c.image_rel) + sum(1 for n in shelf_notes if n.first_image)
    return {
        "vault": str(vault),
        "home": str(home_path),
        "archetype": archetype,
        "theme": chosen_theme,
        "bottom_module": chosen_bottom,
        "title": title,
        "notes_count": len(notes),
        "rail_count": len(rail_cards),
        "todos_shown": len(todo_items),
        "todos_total": total_todos,
        "shelf_count": len(shelf_notes),
        "folder_cards_count": len(folder_cards),
        "real_covers_used": real_img_used,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="一键生成 0 插件 Obsidian 可视化工作台首页")
    parser.add_argument("vault", nargs="?", help="Obsidian 笔记库文件夹路径（留空则交互式输入）")
    parser.add_argument("--title", help="自定义首页主标题（可选）")
    parser.add_argument("--archetype", choices=list(ARCHETYPES.keys()), help="强制指定风格语义（默认自动识别）")
    parser.add_argument("--theme", choices=list(THEMES.keys()), help="切换预设配色主题：editorial / ink / studio（默认随角色自动匹配）")
    parser.add_argument("--rail", type=int, help="顶部核心卡片数量（2–6，默认 4）")
    parser.add_argument("--bottom", choices=["auto", "gallery", "folders", "tags", "none"], default="auto", help="底栏模块：auto / gallery(画廊) / folders(板块快览) / tags(高频标签) / none(极简隐藏)")
    parser.add_argument("--pin-home", action="store_true", help="将首页以阅读模式并固定在左上角首标签（不关闭原有标签）")
    parser.add_argument("--no-menu", action="store_true", help="只生成，不显示个性化菜单")
    parser.add_argument("--no-open", action="store_true", help="生成后不自动拉起 Obsidian")
    args = parser.parse_args()

    interactive = sys.stdin.isatty() and sys.stdout.isatty() and not args.no_menu
    ui = _UI() if interactive else None
    if ui is not None:
        ui.set_title("🏡 Obsidian Home · 首页生成器")
        ui.clear()
        ui.banner()

    vault_arg = clean_dragged_path(args.vault) if args.vault else ""
    if not vault_arg:
        if ui is not None:
            while True:
                try:
                    raw = ui.prompt("📂 把你的 Obsidian 笔记库文件夹直接拖进来，按回车就好：")
                except (EOFError, KeyboardInterrupt):
                    print()
                    return 0
                vault_arg = clean_dragged_path(raw)
                if not vault_arg:
                    print(f"  {ui.dim('没有检测到文件夹，关掉窗口或下次再试就好～')}")
                    return 0
                if Path(vault_arg).expanduser().is_dir():
                    break
                print(f"  {ui.warm('没找到这个文件夹哦，确认拖的是整个笔记库目录再试一次：')}")
                print()
        else:
            print("请把你的 Obsidian 笔记库文件夹拖到这里，然后按回车：")
            vault_arg = clean_dragged_path(input("> "))

    if not vault_arg:
        print("未输入目录，已退出。")
        return 1

    while True:
        try:
            res = generate_home(
                Path(vault_arg),
                custom_title=args.title,
                force_archetype=args.archetype,
                theme_key=args.theme,
                rail_limit=args.rail,
                bottom_mode=args.bottom,
                pin_home=args.pin_home,
                interactive=interactive,
                auto_open=interactive and not args.no_open,
                allow_switch=interactive,
            )
        except (ValueError, OSError) as exc:
            if ui is not None:
                print(f"\n  {ui.warm(f'有点小状况：{exc}')}\n")
                return 1
            parser.error(str(exc))
        next_vault = res.pop("_next_vault", None)
        if next_vault and interactive:
            vault_arg = str(next_vault)
            continue
        break
    if not interactive:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
