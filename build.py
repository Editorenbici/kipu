#!/usr/bin/env python3
"""
Kipu — Generador de sitio estático para el repositorio educativo Yachana Wasi.
Convierte archivos markdown en content/ a HTML usando templates/.
"""

import os
import re
import shutil
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).parent
CONTENT = ROOT / "content"
TEMPLATES = ROOT / "templates"
OUTPUT = ROOT / "dist"
STATIC = ROOT / "static"


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Extrae frontmatter YAML de un archivo .md."""
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    meta = {}
    for line in parts[1].strip().split("\n"):
        if ":" in line:
            key, val = line.split(":", 1)
            meta[key.strip()] = val.strip()
    return meta, parts[2].strip()


def render_markdown(text: str) -> str:
    """Convierte markdown básico a HTML. Soporta [embed:video], [embed:threejs], [embed:rive]."""
    html = text

    # Headers
    html = re.sub(r"^#### (.+)$", r"<h4>\1</h4>", html, flags=re.MULTILINE)
    html = re.sub(r"^### (.+)$", r"<h3>\1</h3>", html, flags=re.MULTILINE)
    html = re.sub(r"^## (.+)$", r"<h2>\1</h2>", html, flags=re.MULTILINE)
    html = re.sub(r"^# (.+)$", r"<h1>\1</h1>", html, flags=re.MULTILINE)

    # Bold + italic
    html = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html)
    html = re.sub(r"\*(.+?)\*", r"<em>\1</em>", html)

    # Links
    html = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2" target="_blank">\1</a>', html)

    # Embeds personalizados
    html = re.sub(
        r"\[embed:video\]",
        '<div class="kipu-embed kipu-video"><iframe src="{{video_url}}" frameborder="0" allowfullscreen></iframe></div>',
        html,
    )
    html = re.sub(
        r"\[embed:threejs\](.*?)\[\/embed\]",
        r'<div class="kipu-embed kipu-threejs" data-scene="\1"><canvas></canvas></div>',
        html,
        flags=re.DOTALL,
    )
    html = re.sub(
        r"\[embed:rive\](.*?)\[\/embed\]",
        r'<div class="kipu-embed kipu-rive"><canvas data-rive="\1"></canvas></div>',
        html,
        flags=re.DOTALL,
    )

    # Párrafos
    paragraphs = []
    for line in html.split("\n"):
        line = line.strip()
        if not line:
            continue
        if line.startswith("<"):
            paragraphs.append(line)
        else:
            paragraphs.append(f"<p>{line}</p>")

    return "\n".join(paragraphs)


def build_page(md_path: Path, breadcrumbs: list) -> str:
    """Construye una página HTML completa desde un archivo .md."""
    with open(md_path) as f:
        content = f.read()

    meta, body = parse_frontmatter(content)
    body_html = render_markdown(body)

    # Reemplazar variables en el HTML
    video_url = meta.get("video_url", "")
    body_html = body_html.replace("{{video_url}}", video_url)

    # Cargar template base
    template_path = TEMPLATES / "base.html"
    with open(template_path) as f:
        template = f.read()

    # Breadcrumbs
    bc_html = '<nav class="kipu-breadcrumbs">'
    bc_html += '<a href="/kipu/">Kipu</a>'
    for crumb in breadcrumbs:
        bc_html += f' <span>/</span> <a href="{crumb["url"]}">{crumb["label"]}</a>'
    bc_html += "</nav>"

    # Variables para el template
    title = meta.get("title", md_path.stem.replace("-", " ").title())
    title = title.strip('"').strip("'")
    vars_map = {
        "{{title}}": title,
        "{{libro}}": meta.get("libro", ""),
        "{{pagina}}": meta.get("pagina", ""),
        "{{slug_original}}": meta.get("slug_original", ""),
        "{{tipo}}": meta.get("tipo", "recurso"),
        "{{content}}": body_html,
        "{{breadcrumbs}}": bc_html,
        "{{build_date}}": datetime.now().strftime("%Y-%m-%d"),
    }

    for key, val in vars_map.items():
        template = template.replace(key, val)

    return template


def build_index(pages: list) -> str:
    """Construye la página principal del repositorio."""
    with open(TEMPLATES / "index.html") as f:
        template = f.read()

    # Agrupar por serie
    series = {}
    for page in pages:
        serie = page["serie"]
        book = page["libro"]
        if serie not in series:
            series[serie] = {}
        if book not in series[serie]:
            series[serie][book] = []
        series[serie][book].append(page)

    content_html = ""
    for serie_name in ["cultiva", "plus", "siembra"]:
        if serie_name not in series:
            continue
        content_html += f'<section class="kipu-serie"><h2>{serie_name.title()}</h2>'
        for book_name, book_pages in sorted(series[serie_name].items()):
            content_html += f'<details><summary>{book_name} ({len(book_pages)} recursos)</summary><ul>'
            for p in sorted(book_pages, key=lambda x: x["slug"]):
                content_html += (
                    f'<li><a href="{p["url"]}">{p["title"]}</a>'
                    f' <span class="kipu-meta">p. {p["pagina"]} — {p["slug"]}</span></li>'
                )
            content_html += "</ul></details>"
        content_html += "</section>"

    return template.replace("{{content}}", content_html)


def discover_pages() -> list:
    """Descubre todos los archivos .md en content/."""
    pages = []
    for md_file in sorted(CONTENT.rglob("*.md")):
        rel = md_file.relative_to(CONTENT)
        parts = rel.parts

        # Determinar serie, libro, slug
        if len(parts) >= 2:
            serie = parts[0]
            book = parts[1] if len(parts) > 1 else ""
            slug_file = parts[-1].replace(".md", "")
        else:
            continue

        with open(md_file) as f:
            meta, _ = parse_frontmatter(f.read())

        url = f"/kipu/{rel.with_suffix('.html')}"

        pages.append(
            {
                "file": md_file,
                "serie": serie,
                "libro": meta.get("libro", book.replace("-", " ").title()),
                "pagina": meta.get("pagina", ""),
                "slug": meta.get("slug_original", slug_file),
                "title": meta.get("title", slug_file.replace("-", " ").title()),
                "url": url,
                "rel": rel,
            }
        )

    return pages


def copy_static():
    """Copia archivos estáticos a dist/."""
    if STATIC.exists():
        shutil.copytree(STATIC, OUTPUT, dirs_exist_ok=True)


def main():
    print("🧶 Kipu — Tejiendo nodos de conocimiento...")
    print()

    # Limpiar output
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir(parents=True)

    # Copiar estáticos
    copy_static()

    # Descubrir páginas
    pages = discover_pages()
    print(f"  📄 {len(pages)} páginas encontradas")

    # Construir cada página
    for page in pages:
        # Breadcrumbs: serie → libro
        breadcrumbs = [
            {"label": page["serie"].title(), "url": f"/kipu/{page['serie']}/"},
            {
                "label": page["libro"],
                "url": f"/kipu/{page['serie']}/{page['file'].parent.name}/",
            },
        ]

        html = build_page(page["file"], breadcrumbs)

        # Guardar
        out_path = OUTPUT / page["rel"].with_suffix(".html")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(html)

        print(f"    ✓ {page['rel']}")

    # Construir índice
    index_html = build_index(pages)
    with open(OUTPUT / "index.html", "w", encoding="utf-8") as f:
        f.write(index_html)
    print(f"    ✓ index.html")

    print()
    print(f"✅ Sitio generado en {OUTPUT}")
    print(f"   Para desarrollo local: python3 -m http.server -d dist")


if __name__ == "__main__":
    main()
