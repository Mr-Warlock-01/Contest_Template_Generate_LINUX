#!/usr/bin/env python3
import os
import re
from pathlib import Path
import subprocess
import shutil
import hashlib

code_dir = "code"
safe_dir = "_minted_files"

def clean_name(name):
    """Remove ordering prefix like 01-, 02-, ..., 99- from folder/file names"""
    parts = name.split('-', 1)
    if len(parts) == 2 and parts[0].isdigit():
        return parts[1]  # return the part after the prefix
    return name

def get_sections():
    sections = []
    for root, dirs, files in os.walk(code_dir):
        # Sort by serial prefix
        files.sort(key=lambda x: int(x.split('-', 1)[0]) if x.split('-', 1)[0].isdigit() else 999)
        dirs.sort()
        subsections = []
        section_name = os.path.basename(root)
        sections.append((section_name, subsections))
        for file_name in files:
            if file_name.startswith('.'):
                continue
            subsection_name = os.path.splitext(file_name)[0]
            relative_path = os.path.join(root, file_name)
            try:
                with open(relative_path, 'r', encoding='utf-8', errors='ignore') as f:
                    number_of_lines = sum(1 for _ in f)
            except Exception:
                number_of_lines = 0

            subsections.append((relative_path, subsection_name, number_of_lines))
    return sections[1:]  # skip root folder itself

def get_style(filename):
    ext = filename.lower().split('.')[-1]
    if ext in ['c', 'cc', 'cpp']:
        return 'c++'
    elif ext == 'java':
        return 'java'
    elif ext == 'py':
        return 'python'
    else:
        return 'text'

def texify(s):
    """Escape LaTeX special characters"""
    replacements = {
        '&': r'\&', '%': r'\%', '$': r'\$', '#': r'\#',
        '_': r'\_', '{': r'\{', '}': r'\}',
        '~': r'\textasciitilde{}', '^': r'\textasciicircum{}',
        '\\': r'\textbackslash{}',
    }
    for old, new in replacements.items():
        s = s.replace(old, new)
    return s

safe_dir = "_minted_files"

def make_safe_copy(original_path):
    """
    Copy original_path into safe_dir with a name that has only safe characters.
    Returns the safe destination path as a POSIX string for use in LaTeX/minted.
    """
    os.makedirs(safe_dir, exist_ok=True)
    p = Path(original_path)
    # deterministic short prefix from original path to avoid collisions
    h = hashlib.md5(str(p).encode('utf-8')).hexdigest()[:8]

    # split name and extension, sanitize the base name
    base = p.stem
    ext = p.suffix  # includes the leading dot, e.g. '.cpp'

    # replace any char that is NOT alnum, dot, underscore or hyphen with underscore
    safe_base = re.sub(r'[^A-Za-z0-9._-]', '_', base)

    # truncate to avoid extremely long filenames (keep room for prefix + ext)
    max_base_len = 100
    if len(safe_base) > max_base_len:
        safe_base = safe_base[:max_base_len]

    dest_name = f"{h}_{safe_base}{ext}"
    dest_path = Path(safe_dir) / dest_name

    try:
        # Only copy if missing or source is newer
        if not dest_path.exists() or os.path.getmtime(original_path) > os.path.getmtime(dest_path):
            shutil.copy2(original_path, dest_path)
    except Exception:
        # fallback binary copy
        with open(original_path, 'rb') as src_f, open(dest_path, 'wb') as dst_f:
            dst_f.write(src_f.read())

    return dest_path.as_posix()


def get_tex(sections):
    tex = ''
    for section_name, subsections in sections:
        clean_section = clean_name(section_name)
        tex += f'\\section{{{texify(clean_section)}}}\n'
        for relative_path, subsection_name, number_of_lines in subsections:
            clean_subsection = clean_name(subsection_name)
            ext = relative_path.lower().split('.')[-1]
            
            if ext in ['cpp','c','cc','py','java']:  # code
                tex += f'\\subsection{{\\small {texify(clean_subsection)}  \\scriptsize}}\n'
                # make a safe copy without spaces/shell-chars and use that path
                safe_path = make_safe_copy(relative_path)
                tex += f'\\inputminted[breaklines, breakanywhere]{{{get_style(relative_path)}}}{{{safe_path}}}\n\n'
            elif ext in ['png','jpg','jpeg','pdf']:  # images
                tex += f'\\begin{{center}}\n\\includegraphics[width=0.9\\linewidth]{{{Path(relative_path).as_posix()}}}\n\\end{{center}}\n\n'
            elif ext in ['tex']:  # text or LaTeX notes
                try:
                    with open(relative_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                        tex += f'{content}\n\n'
                except Exception:
                    continue
    return tex

if __name__ == "__main__":
    sections = get_sections()
    tex = get_tex(sections)

    with open('contents.tex', 'w', encoding='utf-8') as f:
        f.write(tex)
    
    # Compile LaTeX
    subprocess.call(["latexmk", "-pdf", "-shell-escape", "-cd", "notebook.tex"])
