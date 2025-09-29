import fitz  # PyMuPDF
import os

def is_scanned(file):
    from pdfminer.high_level import extract_text
    text = extract_text(file)
    scan = False
    if len(text)<100:
        scan = True
    elif len(text)>1000:
        scan=False
    else:
        lines = text.split('\n')
        scan  = True
        for line in lines:
            line = line.strip()
            if len(line) >10 and not line.startswith("![]"):
                scan =False
    return scan

def pdf2png(pdf_path, output_folder):
    # 确保输出文件夹存在
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)
    # 打开PDF文件
    pdf_document = fitz.open(pdf_path)
    # 遍历PDF中的每一页
    for page_number in range(len(pdf_document)):
        # 获取页面
        page = pdf_document[page_number]
        # 将页面渲染为PNG图像
        pix = page.get_pixmap()
        # 定义输出图像的文件路径
        output_file = os.path.join(output_folder, f"page_{page_number + 1}.png")
        # 保存图像
        pix.save(output_file)
        if page_number > 20:
            break
    # 关闭PDF文件
    pdf_document.close()


def split_pdf(input_pdf_path, output_dir, pages_per_split):
    # 打开PDF文件
    pdf_document = fitz.open(input_pdf_path)
    total_pages = len(pdf_document)
    # 根据每个小PDF的页数切分
    for i in range(0, total_pages, pages_per_split):
        start_page = i
        end_page = min(i + pages_per_split, total_pages)
        # 创建一个新的PDF文档来保存切割后的页面
        pdf_writer = fitz.open()
        for page_number in range(start_page, end_page):
            pdf_writer.insert_pdf(pdf_document, from_page=page_number, to_page=page_number)
        # 保存新的PDF文档
        output_pdf_path = f"{output_dir}/{start_page + 1}_to_{end_page}.pdf"
        pdf_writer.save(output_pdf_path)
        pdf_writer.close()
    # 关闭原始PDF文件
    pdf_document.close()