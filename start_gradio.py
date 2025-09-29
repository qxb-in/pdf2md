import os
import cv2
import re

import tempfile
import shutil
import gradio as gr
import fitz
import base64
from PIL import Image
import numpy as np
import shutil

from paddleocr import PPStructure, save_structure_res
from service.utility import get_image_file_list, check_and_read
from service.logging import get_logger
from service.docx2md import doc2html
from service import markdownify
from service.pdf_service import is_scanned

engine = PPStructure(recovery=True,lang="ch")
logger = get_logger()
output = './output'

def file_recover(file):
    global tmpdir
    # 将文件复制到临时目录中
    shutil.copy(file.name, tmpdir)
    # 获取上传Gradio的文件名称
    FileName = os.path.basename(file.name)
    # 获取拷贝在临时目录的新的文件地址
    NewfilePath = os.path.join(tmpdir, FileName)
    # 打开复制到新路径后的文件
    with open(NewfilePath, 'rb') as file:
        # 在本地电脑打开一个新的文件，并且将上传文件内容写入到新文件
        image_dir = os.path.join('./data', FileName)
        with open(image_dir, 'wb') as w:
            w.write(file.read())
    # 获取文件名
    file_name = file.name
    # 分割文件名获取扩展名
    img_name, e = os.path.splitext(file_name)

    if e in ['.png','.jpg']:
        img = cv2.imread(image_dir)
        logger.info('processing {}:'.format(image_dir))
        # 使用ppstructure识别结构，文字，图片等结果
        result = engine(img)
        # 保存docx中的文件的函数，包括txt,excel和png
        save_structure_res(result, output, img_name)
        all_res = []
        if result != []:
            from copy import deepcopy
            from service.recovery_to_doc import sorted_layout_boxes
            h, w, _ = img.shape
            result_cp = deepcopy(result)
            # 将txt文本按从上到下，从左到右排序保存读取
            result_sorted = sorted_layout_boxes(result_cp, w)
            all_res += result_sorted
        if all_res != []:
            try:
                from service.recovery_to_doc import convert_info_docx
                # 将图像，文本，表格等写入docx
                convert_info_docx(img, all_res, output, img_name)
            except Exception as ex:
                logger.error("error in layout recovery image:{}, err msg: {}".format(img_name, ex))

            for item in all_res:
                item.pop('img',None)
                item.pop('res',None)
                logger.info(item)
            logger.info('result save to {}'.format(output))

            docx_file = os.path.join(output, '{}_ocr.docx'.format(img_name))
            md = markdownify.markdownify(doc2html(docx_file,"./output/",img_name))
            return docx_file ,md
        
    if e == '.pdf':
        # 从上面的文件夹中读取文件列表
        image_file_list = get_image_file_list(image_dir)
        
        for img_path in image_file_list:
            # 去除扩展名
            img_name = os.path.basename(img_path).split('.')[0]
            logger.info('{}{}{}'.format('*' * 10, img_path, '*' * 10))
            # 返回一个包含所有页面图像的列表，以及两个布尔值，
            # 分别表示两个标志位，分别表示是否是 GIF 或 PDF。
            img, flag_gif, flag_pdf = check_and_read(img_path) # F, T
            # 使用 pdf2docx 库将 PDF 文件转换为 DOCX 格式，并保存到指定的输出路径
            if not is_scanned(img_path) and flag_pdf:
                from pdf2docx.converter import Converter
                docx_file = os.path.join(output, '{}.docx'.format(img_name))
                cv = Converter(img_path)
                cv.convert(docx_file)
                cv.close()
                logger.info('docx save to {}'.format(docx_file))
                md = markdownify.markdownify(doc2html(docx_file,"./output/",img_name))
                return docx_file ,md
            if flag_pdf:
                img_paths = []
                # 遍历pdf的每一页图像
                for index, pdf_img in enumerate(img):
                    os.makedirs(os.path.join(output, img_name), exist_ok=True)
                    pdf_img_path = os.path.join(output, img_name, img_name + '_' + str(index) + '.jpg')
                    cv2.imwrite(pdf_img_path, pdf_img)
                    img_paths.append([pdf_img_path, pdf_img])

            all_res = []
            for index, (new_img_path, img) in enumerate(img_paths):
                logger.info('processing {}/{} page:'.format(index + 1,len(img_paths)))
                new_img_name = os.path.basename(new_img_path).split('.')[0]
                # 使用ppstructure识别结构，文字，图片等结果
                result = engine(img, img_idx=index)
                # 保存docx中的文件的函数，包括txt,excel和png
                save_structure_res(result, output, img_name, index)

                if result != []:
                    from copy import deepcopy
                    from service.recovery_to_doc import sorted_layout_boxes
                    h, w, _ = img.shape
                    result_cp = deepcopy(result)
                    # 将txt文本按从上到下，从左到右排序保存读取
                    result_sorted = sorted_layout_boxes(result_cp, w)
                    all_res += result_sorted

            if all_res != []:
                try:
                    from service.recovery_to_doc import convert_info_docx
                    # 将图像，文本，表格等写入docx
                    convert_info_docx(img, all_res, output, img_name)
                except Exception as ex:
                    logger.error("error in layout recovery image:{}, err msg: {}".format(img_name, ex))
                    continue

                for item in all_res:
                    item.pop('img',None)
                    item.pop('res',None)
                    logger.info(item)
                logger.info('result save to {}'.format(output))

                docx_file = os.path.join(output, '{}_ocr.docx'.format(img_name))
                md = markdownify.markdownify(doc2html(docx_file,"./output/",img_name))
                return docx_file ,md


def main():
    global tmpdir
    # 创建临时目录，离开时删除
    if not os.path.exists('./data/tmp'):
        os.makedirs('./data/tmp')
    with tempfile.TemporaryDirectory(dir='./data/tmp') as tmpdir:
        # 创建Gradio界面
        iface = gr.Interface(
            fn=file_recover,                       
            inputs=[
                gr.File(label="上传文件"), # 输入类型为文件
            ],              
            outputs=[
                gr.File(label="下载文件"),
                gr.Markdown()
            ],         
            title="版面恢复",                
            description="请上传 pdf 或 图片"  
        )
        # 启动Gradio应用
        iface.launch(server_name='0.0.0.0', server_port=5010)


if __name__ == '__main__':
    main()