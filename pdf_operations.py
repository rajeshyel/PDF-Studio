import fitz  # PyMuPDF
import os

def _open_pdf(path, password=None):
    doc = fitz.open(path)
    if doc.is_encrypted:
        if password:
            doc.authenticate(password)
        else:
            doc.authenticate("")
    return doc

def _save_with_options(doc, output_path, compress=False, discard_bookmarks=False):
    """Internal helper to save a document with advanced options."""
    save_args = {
        "garbage": 3 if compress else 1,
        "deflate": compress,
    }
    if discard_bookmarks:
        doc.set_toc([])
        
    doc.save(output_path, **save_args)

def merge_pdfs(input_paths, output_path, passwords=None, normalize="None", 
               compress=False, discard_bookmarks=False):
    """
    Merges multiple PDF files into one.
    """
    if passwords is None: passwords = {}
    if not input_paths: raise ValueError("No input files.")
    if not output_path: raise ValueError("No output path.")
        
    merged_doc = fitz.open()
    try:
        docs = []
        for path in input_paths:
            doc = _open_pdf(path, passwords.get(path))
            docs.append(doc)
            
            if normalize == "None" or not normalize:
                merged_doc.insert_pdf(doc)
            else:
                target_size = normalize.lower()
                try:
                    base_width, base_height = fitz.paper_size(target_size)
                except Exception:
                    base_width, base_height = fitz.paper_size("a4")

                for page_num in range(len(doc)):
                    src_page = doc[page_num]
                    src_rect = src_page.rect
                    if src_rect.width > src_rect.height:
                        width, height = max(base_width, base_height), min(base_width, base_height)
                    else:
                        width, height = min(base_width, base_height), max(base_width, base_height)
                    
                    target_rect = fitz.Rect(0, 0, width, height)
                    new_page = merged_doc.new_page(width=width, height=height)
                    new_page.show_pdf_page(target_rect, doc, src_page.number)
                    
        _save_with_options(merged_doc, output_path, compress, discard_bookmarks)
    finally:
        for doc in docs: doc.close()
        merged_doc.close()

def split_pdf(input_path, output_dir, password=None, 
              compress=False, discard_bookmarks=False):
    """Splits a PDF file into individual 1-page PDF files."""
    if not input_path: raise ValueError("No input file.")
    if not output_dir: raise ValueError("No output directory.")
        
    os.makedirs(output_dir, exist_ok=True)
    base_name = os.path.splitext(os.path.basename(input_path))[0]

    with _open_pdf(input_path, password) as doc:
        for i in range(len(doc)):
            output_path = os.path.join(output_dir, f"{base_name}_page_{i+1}.pdf")
            new_doc = fitz.open()
            new_doc.insert_pdf(doc, from_page=i, to_page=i)
            _save_with_options(new_doc, output_path, compress, discard_bookmarks)
            new_doc.close()

def extract_pages(input_path, pages, output_path, password=None, 
                  compress=False, discard_bookmarks=False):
    """Extracts specific pages from a PDF file."""
    if not input_path: raise ValueError("No input file.")
    if not pages: raise ValueError("No pages.")
    if not output_path: raise ValueError("No output path.")

    new_doc = fitz.open()
    try:
        doc = _open_pdf(input_path, password)
        try:
            for page_num in sorted(pages):
                if 0 <= page_num < len(doc):
                    new_doc.insert_pdf(doc, from_page=page_num, to_page=page_num)
            _save_with_options(new_doc, output_path, compress, discard_bookmarks)
        finally:
            doc.close()
    finally:
        new_doc.close()

def delete_pages(input_path, output_path, pages_to_delete, password=None, 
                 compress=False, discard_bookmarks=False):
    """Deletes specific pages from a PDF file."""
    doc = _open_pdf(input_path, password)
    try:
        doc.delete_pages(pages_to_delete)
        _save_with_options(doc, output_path, compress, discard_bookmarks)
    finally:
        doc.close()

def compress_pdf(input_path, output_path, password=None, level="Medium",
                 discard_bookmarks=False):
    """Compresses a PDF file with varying levels of intensity."""
    try:
        doc = _open_pdf(input_path, password)
        # We'll map 'level' to our compress flag
        compress = level in ["Medium", "High"]
        _save_with_options(doc, output_path, compress, discard_bookmarks)
    finally:
        if 'doc' in locals() and doc: doc.close()

def rotate_pdf(input_path, output_path, rotations, password=None, 
               compress=False, discard_bookmarks=False):
    """Rotates specific pages of a PDF file."""
    try:
        doc = _open_pdf(input_path, password)
        all_rotation = rotations.get("all", 0)
        for i in range(len(doc)):
            page = doc[i]
            current_rot = page.rotation
            additional_rot = rotations.get(i, all_rotation)
            if additional_rot != 0:
                page.set_rotation((current_rot + additional_rot) % 360)
        _save_with_options(doc, output_path, compress, discard_bookmarks)
    finally:
        if 'doc' in locals() and doc: doc.close()

def images_to_pdf(image_paths, output_path, 
                  compress=False, discard_bookmarks=False):
    """Converts a list of images to a single PDF file."""
    doc = fitz.open()
    try:
        for img_path in image_paths:
            imgdoc = fitz.open(img_path)
            pdfbytes = imgdoc.convert_to_pdf()
            imgpdf = fitz.open("pdf", pdfbytes)
            doc.insert_pdf(imgpdf)
            imgdoc.close()
            imgpdf.close()
        _save_with_options(doc, output_path, compress, discard_bookmarks)
    finally:
        doc.close()

def organize_pdf(instructions, output_path, passwords=None, 
                 compress=False, discard_bookmarks=False):
    """Creates a new PDF by organizing pages according to instructions."""
    if not instructions: raise ValueError("No instructions.")
    if passwords is None: passwords = {}

    new_doc = fitz.open()
    opened_docs = {}
    ref_width, ref_height = 595, 842 # A4 fallback
    try:
        for filepath, page_index in instructions:
            if filepath:
                if filepath not in opened_docs:
                    opened_docs[filepath] = _open_pdf(filepath, passwords.get(filepath))
                d = opened_docs[filepath]
                if 0 <= page_index < len(d):
                    rect = d[page_index].rect
                    ref_width, ref_height = rect.width, rect.height
                    break

        for filepath, page_index in instructions:
            if filepath is None:
                new_doc.new_page(width=ref_width, height=ref_height)
            else:
                if filepath not in opened_docs:
                    opened_docs[filepath] = _open_pdf(filepath, passwords.get(filepath))
                src_doc = opened_docs[filepath]
                new_doc.insert_pdf(src_doc, from_page=page_index, to_page=page_index)
        
        _save_with_options(new_doc, output_path, compress, discard_bookmarks)
    finally:
        for doc in opened_docs.values(): doc.close()
        new_doc.close()

def flatten_pdf(input_path, output_path, password=None, dpi=200, 
                compress=False, discard_bookmarks=False):
    """Flattens a PDF by rasterizing each page."""
    doc = _open_pdf(input_path, password)
    new_doc = fitz.open()
    try:
        for page in doc:
            pix = page.get_pixmap(matrix=fitz.Matrix(dpi/72, dpi/72))
            new_page = new_doc.new_page(width=page.rect.width, height=page.rect.height)
            new_page.insert_image(page.rect, pixmap=pix)
        _save_with_options(new_doc, output_path, compress, discard_bookmarks)
    finally:
        doc.close()
        new_doc.close()
