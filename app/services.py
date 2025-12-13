import os
import re
import csv
import subprocess
import tiktoken
import openai
from PyPDF2 import PdfReader
from docx import Document as DocxDocument
from odf.opendocument import load as odf_load
from odf.text import P as OdfParagraph
import openpyxl
import xlrd
from app import db
from app.models import Rag, Document, Chunk, Settings


def configure_openai():
    settings = Settings.query.first()
    api_key = settings.openai_api_key if settings else None
    if not api_key:
        raise ValueError("OpenAI API Key não configurada. Vá em Configurações para adicionar.")
    openai.api_key = api_key


def normalize_text(text: str) -> str:
    if not text:
        return ""

    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Remove hyphenation line breaks: "palavra-\ncontinua" -> "palavracontinua"
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)

    # Preserve paragraph breaks (\n\n) but remove single line breaks (common in PDFs).
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = text.replace("\n\n", "__PARA_BREAK__")
    text = re.sub(r"[ \t]*\n+[ \t]*", " ", text)
    text = text.replace("__PARA_BREAK__", "\n\n")

    # Collapse multiple spaces
    text = re.sub(r"\s{2,}", " ", text)

    return text.strip()


def extract_text_from_file(filepath, filename):
    ext = filename.rsplit('.', 1)[-1].lower()
    
    if ext == 'txt' or ext == 'md':
        with open(filepath, 'r', encoding='utf-8') as f:
            return normalize_text(f.read())
    
    elif ext == 'pdf':
        reader = PdfReader(filepath)
        text = ""
        for page in reader.pages:
            text += (page.extract_text() or "") + "\n"
        return normalize_text(text)
    
    elif ext == 'docx':
        doc = DocxDocument(filepath)
        text = "\n".join([para.text for para in doc.paragraphs])
        return normalize_text(text)

    elif ext == 'csv':
        rows = []
        with open(filepath, 'r', encoding='utf-8', errors='replace', newline='') as f:
            reader = csv.reader(f)
            for row in reader:
                rows.append("\t".join(row))
        return normalize_text("\n".join(rows))

    elif ext == 'xlsx':
        wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)
        parts = []
        for sheet in wb.worksheets:
            parts.append(f"# {sheet.title}")
            for row in sheet.iter_rows(values_only=True):
                parts.append("\t".join(["" if v is None else str(v) for v in row]))
        return normalize_text("\n".join(parts))

    elif ext == 'xls':
        book = xlrd.open_workbook(filepath)
        parts = []
        for sheet in book.sheets():
            parts.append(f"# {sheet.name}")
            for r in range(sheet.nrows):
                row = sheet.row_values(r)
                parts.append("\t".join(["" if v is None else str(v) for v in row]))
        return normalize_text("\n".join(parts))

    elif ext == 'odt':
        doc = odf_load(filepath)
        paragraphs = doc.getElementsByType(OdfParagraph)
        parts = []
        for p in paragraphs:
            parts.append("".join([n.data for n in p.childNodes if getattr(n, 'data', None)]))
        return normalize_text("\n".join(parts))

    elif ext == 'doc':
        proc = subprocess.run(
            ['antiword', filepath],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise ValueError("Falha ao extrair texto do .doc (antiword)")
        return normalize_text(proc.stdout)
    
    else:
        raise ValueError(f"Formato de arquivo não suportado: {ext}")


def chunk_text(text, chunk_size=500, overlap=50):
    encoding = tiktoken.encoding_for_model("gpt-3.5-turbo")
    tokens = encoding.encode(text)
    
    chunks = []
    start = 0
    
    while start < len(tokens):
        end = start + chunk_size
        chunk_tokens = tokens[start:end]
        chunk_text = encoding.decode(chunk_tokens)
        chunks.append(chunk_text)
        start = end - overlap
    
    return chunks


def generate_embedding(text):
    configure_openai()
    response = openai.Embedding.create(
        model="text-embedding-3-small",
        input=text
    )
    return response["data"][0]["embedding"]


def process_document(rag_id, filepath, original_filename, file_size):
    text = extract_text_from_file(filepath, original_filename)
    
    chunks = chunk_text(text)
    
    document = Document(
        rag_id=rag_id,
        filename=os.path.basename(filepath),
        original_filename=original_filename,
        file_size=file_size
    )
    db.session.add(document)
    db.session.flush()
    
    for i, chunk_content in enumerate(chunks):
        embedding = generate_embedding(chunk_content)
        chunk = Chunk(
            document_id=document.id,
            content=chunk_content,
            embedding=embedding,
            chunk_index=i
        )
        db.session.add(chunk)
    
    db.session.commit()
    return document


def search_rag(rag_id, query, top_k=5):
    query_embedding = generate_embedding(query)
    
    results = db.session.query(
        Chunk.content,
        Chunk.chunk_index,
        Document.original_filename,
        Chunk.embedding.cosine_distance(query_embedding).label('distance')
    ).join(Document).filter(
        Document.rag_id == rag_id
    ).order_by('distance').limit(top_k).all()
    
    return [
        {
            'content': r.content,
            'chunk_index': r.chunk_index,
            'filename': r.original_filename,
            'similarity': 1 - r.distance
        }
        for r in results
    ]


def delete_document(document_id):
    document = Document.query.get(document_id)
    if document:
        db.session.delete(document)
        db.session.commit()
        return True
    return False


def delete_rag(rag_id):
    rag = Rag.query.get(rag_id)
    if rag:
        db.session.delete(rag)
        db.session.commit()
        return True
    return False
