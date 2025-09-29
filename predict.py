from pathlib import Path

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

from service.pdf_service import is_scanned

def predict_recover(file_path):
    output = './output/'
    if not os.path.exists(output):
        os.makedirs(output)
    file_path = Path(file_path)
    img_name = file_path.stem

    if file_path.suffix in ['.jpg', '.png', 'jpeg']:
        engine = PPStructure(recovery=True,lang="ch")
        img = cv2.imread(str(file_path))
        # 使用ppstructure识别结构，文字，图片等结果
        result = engine(img)
        # 保存docx中的文件的函数，包括txt,excel和png
        save_structure_res(result, output, img_name)
        all_res = []
        if result != []:
            from service.recovery_to_doc import sorted_layout_boxes
            from copy import deepcopy
            h, w, _ = img.shape
            result_cp = deepcopy(result)
            # 将txt文本按从上到下，从左到右排序保存读取
            result_sorted = sorted_layout_boxes(result_cp, w)
            all_res += result_sorted
        if all_res != []:
            from service.recovery_to_doc import convert_info_docx
            # 将图像，文本，表格等写入docx
            convert_info_docx(img, all_res, output, img_name)

            docx_file = os.path.join(output, '{}_ocr.docx'.format(img_name))
            return doc2html(docx_file, output, img_name)
        
    if file_path.suffix == '.pdf':
        # 返回一个包含所有页面图像的列表，以及两个布尔值，
        # 分别表示两个标志位，分别表示是否是 GIF 或 PDF。
        img, flag_gif, flag_pdf = check_and_read(str(file_path)) # F, T
        # 使用 pdf2docx 库将 PDF 文件转换为 DOCX 格式，并保存到指定的输出路径
        # 如果不是扫描件，则使用pdf2docx库处理，如果是扫描件，用ocr模型来识别
        if not is_scanned(str(file_path)) and flag_pdf:
            from pdf2docx.converter import Converter
            docx_file = os.path.join(output, '{}.docx'.format(img_name))
            cv = Converter(str(file_path))
            cv.convert(docx_file)
            cv.close()
            return doc2html(docx_file, output, img_name)

        if flag_pdf:
            engine = PPStructure(recovery=True,lang="ch")
            img_paths = []
            # 遍历pdf的每一页图像
            for index, pdf_img in enumerate(img):
                os.makedirs(os.path.join(output, img_name), exist_ok=True)
                pdf_img_path = os.path.join(output, img_name, img_name + '_' + str(index) + '.jpg')
                cv2.imwrite(pdf_img_path, pdf_img)
                img_paths.append([pdf_img_path, pdf_img])

        all_res = []
        for index, (new_img_path, img) in enumerate(img_paths):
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
            from service.recovery_to_doc import convert_info_docx
            # 将图像，文本，表格等写入docx
            convert_info_docx(img, all_res, output, img_name)

            docx_file = os.path.join(output, '{}_ocr.docx'.format(img_name))
            return doc2html(docx_file, output, img_name)

