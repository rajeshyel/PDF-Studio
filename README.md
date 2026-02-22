# PDF Studio Pro (Qt Edition)

A modern, high-performance desktop PDF toolkit built with Python and PySide6 (Qt).

## Features
- **🏠 Dashboard**: Quick access to all PDF tools.
- **➕ Merge PDFs**: Combine multiple PDF files into one.
- **✂️ Split PDF**: Split a PDF into individual pages.
- **📄 Extract Pages**: Create a new PDF from selected page ranges.
- **🗜️ Compress PDF**: Optimize and shrink PDF file size.
- **🔄 Rotate PDF**: Rotate document pages with visual thumbnails and bulk selection.
- **🖼️ Images to PDF**: Convert collections of images (JPG, PNG) into a single PDF.
- **🗑️ Delete Pages**: Remove specific pages from a document.
- **📂 Organize PDF**: A visual workspace to rearrange, add, or delete pages with drag-and-drop.
- **📝 Flatten PDF**: Rasterize forms, signatures, and annotations to prevent further editing.

## Advanced Settings
- **Compression**: Garbage collection and deflation to keep file sizes small.
- **Bookmark Management**: Option to discard source bookmarks for a cleaner output.

## Installation

1. Clone the repository:
   ```bash
   git clone <your-repository-url>
   cd PDFTool
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Run the application:
   ```bash
   python main_qt.py
   ```

## Bug Reports

If you encounter any issues or have suggestions, please open an issue on the [GitHub Issues](<your-repository-url>/issues) page. Please include:
- A description of the error.
- The PDF file type you were working with (if possible).
- Any error messages from the console.

## Dependencies
- [PySide6](https://pypi.org/project/PySide6/) (Qt for Python)
- [PyMuPDF](https://pypi.org/project/PyMuPDF/) (fitz)

## License
This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
