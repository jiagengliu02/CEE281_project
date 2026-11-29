"""Typeset the six-page design record and its expanded edition from the same text.

Usage: python tools/reporting/render_project_report.py [--output DIRECTORY]
Source chapters in docs/reports/project_design_record.md use level-two page titles.
"""
import argparse
from pathlib import Path
import re
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'docs/reports/project_design_record.md'


def page_number(p):
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.add_run('CEE 181/281   •   Fall 2026          ')
    field = OxmlElement('w:fldSimple')
    field.set(qn('w:instr'), 'PAGE')
    p._p.append(field)


def inline(p, text):
    for i,part in enumerate(re.split(r'\*\*(.*?)\*\*',text)):
        last=0
        for link in re.finditer(r'\[([^\]]+)\]\((https?://[^)]+)\)',part):
            p.add_run(part[last:link.start()]).bold=(i%2==1)
            anchor=OxmlElement('w:hyperlink')
            anchor.set(qn('r:id'),p.part.relate_to(link.group(2),RT.HYPERLINK,is_external=True))
            run=OxmlElement('w:r');prop=OxmlElement('w:rPr');color=OxmlElement('w:color')
            color.set(qn('w:val'),'23526E');prop.append(color);run.append(prop)
            content=OxmlElement('w:t');content.text=link.group(1);run.append(content)
            anchor.append(run);p._p.append(anchor);last=link.end()
        p.add_run(part[last:]).bold=(i%2==1)


def make_table(doc, lines):
    data = [[v.strip() for v in line.strip('|').split('|')] for line in lines]
    data = [r for r in data if any(c.strip('-: ') for c in r)]
    table = doc.add_table(rows=0, cols=len(data[0]))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = 'Table Grid'
    widths = {'Evaluation block': [1.9, .9, 3.85], 'Source': [2.65, 4.0]}.get(data[0][0])
    if widths:
        table.autofit=False
        for col,width in zip(table.columns,widths):
            col.width=Inches(width)
    borders = OxmlElement('w:tblBorders')
    for side in ('top','bottom','left','right','insideH','insideV'):
        edge=OxmlElement('w:'+side)
        for key,val in [('val','single'),('sz','5'),('color','D9D9D9')]:
            edge.set(qn('w:'+key),val)
        borders.append(edge)
    table._tbl.tblPr.append(borders)
    row_spacing = 2 if data[0][0:3] == ['Vehicles/h', 'Peds/h', 'Plan'] else 3
    for i,row in enumerate(data):
        cells=table.add_row().cells
        for j,value in enumerate(row):
            cell=cells[j]
            if widths:cell.width=Inches(widths[j])
            cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p=cell.paragraphs[0]
            p.paragraph_format.space_after=Pt(row_spacing)
            p.paragraph_format.space_before=Pt(row_spacing)
            if j and len(value)<23:p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            r=p.add_run(value);r.font.size=Pt(10);r.bold=(i==0)
            shade=OxmlElement('w:shd')
            shade.set(qn('w:fill'),'304D60' if i==0 else ('F2F5F6' if i%2==0 else 'FFFFFF'))
            cell._tc.get_or_add_tcPr().append(shade)
            if i==0:r.font.color.rgb=RGBColor.from_string('FFFFFF')


def build(pages, output):
    doc=Document();sec=doc.sections[0]
    sec.page_width=Inches(8.5);sec.page_height=Inches(11)
    sec.left_margin=sec.right_margin=Inches(.87)
    sec.top_margin=Inches(.78);sec.bottom_margin=Inches(.70)
    page_number(sec.footer.paragraphs[0])
    for name,size in [('Normal',11),('Title',27),('Heading 1',20),('Heading 2',13),('Caption',9.5)]:
        style=doc.styles[name];style.font.name='Calibri';style.font.size=Pt(size)
        style.font.color.rgb=RGBColor(0,0,0)
        style.paragraph_format.space_before=Pt(5 if name.startswith('Heading') else 0)
        style.paragraph_format.space_after=Pt(7);style.paragraph_format.line_spacing=1.12
    for border in doc.styles['Title']._element.xpath('.//w:pBdr'):
        border.getparent().remove(border)
    doc.core_properties.title=pages[0][0]
    doc.core_properties.author='Jiageng Liu and Nasser Alsowyan'
    for i,(title,body) in enumerate(pages):
        heading = doc.add_paragraph(title, style='Heading 1' if i else 'Title')
        if i:
            heading.paragraph_format.page_break_before = True
        lines=[s.strip() for s in body.splitlines() if s.strip()]
        j=0
        while j<len(lines):
            line=lines[j];j+=1
            if line.startswith('|'):
                table=[line]
                while j<len(lines) and lines[j].startswith('|'):
                    table.append(lines[j]);j+=1
                make_table(doc,table)
            elif line.startswith('### '):doc.add_paragraph(line[4:],style='Heading 2')
            elif line.startswith('!['):
                caption,path=re.fullmatch(r'!\[(.*?)\]\((.*?)\)',line).groups()
                p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.keep_with_next=True;p.paragraph_format.space_after=Pt(2)
                width = 5.15 if path.endswith('geometry_review.png') else 6.55
                p.add_run().add_picture(str((SOURCE.parent/path).resolve()),width=Inches(width))
                doc.add_paragraph(caption,'Caption')
            else:
                paragraph = doc.add_paragraph()
                if j > 1 and lines[j - 2].startswith('|'):
                    paragraph.paragraph_format.space_before = Pt(6)
                inline(paragraph, line)
    doc.save(output)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=SOURCE.parent)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    sections=re.split(r'^## (.+)\n',SOURCE.read_text(),flags=re.M)
    pages=list(zip(sections[1::2],sections[2::2]))
    build(pages[:6],args.output/'final_report_six_pages.docx')
    build(pages,args.output/'final_report_full.docx')
