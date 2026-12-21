from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from docx import Document
from pypdf import PdfWriter
from app.source_intake import decode_text, metadata_for

def test_text_encoding_and_markdown_structure(tmp_path):
 text,encoding=decode_text('café'.encode('cp1252'))
 assert text=='café' and encoding=='cp1252'
 p=tmp_path/'story.md';p.write_text('# Title\n\nScene text',encoding='utf-8')
 content,meta,refs=metadata_for(p,'.md',p.read_bytes())
 assert meta['line_count']==3 and refs[0]['text']=='Title' and content.endswith('Scene text')

def test_pdf_and_docx_extractors(tmp_path):
 writer=PdfWriter();writer.add_blank_page(width=612,height=792);pdf=tmp_path/'blank.pdf'
 with pdf.open('wb') as f:writer.write(f)
 text,meta,refs=metadata_for(pdf,'.pdf',pdf.read_bytes())
 assert meta['page_count']==1 and refs[0]['page']==1
 doc=Document();doc.add_heading('Chapter One',level=1);doc.add_paragraph('A character enters the room.')
 docx=tmp_path/'story.docx';doc.save(docx)
 text,meta,refs=metadata_for(docx,'.docx',docx.read_bytes())
 assert 'A character enters the room.' in text and meta['paragraph_count']==2
 assert any(x['style'].startswith('Heading') for x in refs)
