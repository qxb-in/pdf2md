import mammoth
import base64
import shutil
import os
import pandas as pd
from bs4 import BeautifulSoup
import json
from service import markdownify
import re

from llama_index.core.node_parser.relational.utils import md_to_df
from llama_index.core.node_parser.relational.base_element import (
        BaseElementNodeParser,
        Element,
    )
from llama_index.core.node_parser import SentenceSplitter


def doc2html(filepath, savepath, docxName, to_md=True):
    if not os.path.exists(savepath + docxName):
        os.mkdir(savepath + docxName)

    class ImageWriter(object):
        def __init__(self, output_dir, docxName):
            self._output_dir = output_dir
            self._docxName = docxName
            self._image_number = 1

        def __call__(self, element):
            extension = element.content_type.partition("/")[2]
            image_filename = "{}/{}.{}".format(self._docxName, self._image_number, extension)
            #             print(image_filename)
            with open(os.path.join(self._output_dir, image_filename), "wb") as image_dest:
                with element.open() as image_source:
                    shutil.copyfileobj(image_source, image_dest)

            self._image_number += 1

            return {"src": image_filename}

    convert_image = mammoth.images.inline(ImageWriter(savepath, docxName))
    res = mammoth.convert_to_html(filepath,
                                  convert_image=convert_image)
    # convert_image=mammoth.images.img_element(convert_image))

    with open("{}/{}.html".format(savepath, docxName), "w", encoding="utf-8") as html_file:
        html_file.write(res.value)

    if to_md:
        md = markdownify.markdownify(res.value, heading_style="ATX")

        with open("{}/{}.md".format(savepath, docxName), "w", encoding="utf-8") as md_file:
            md_file.write(md)
            return md

    return res.value


def text_split(text, max_len=512, paragraph_separator="\n"):
    r"""Break text into splits that are smaller than chunk size.

            The order of splitting is:
            1. split by paragraph separator
            2. split by chunking tokenizer (default is nltk sentence tokenizer)
            3. split by second chunking regex (default is "[^,\.;]+[,\.;]?")
            4. split by default separator (" ")
    """
    text_splitter = SentenceSplitter(chunk_size=max_len, chunk_overlap=int(max_len/4),paragraph_separator=paragraph_separator)
    spans = text_splitter.split_text(text)
    return spans

def md_table_split(table_element, max_len=800):

    node_id = table_element.id
    lines = table_element.element.split("\n")
    num = len(lines[0].split("|"))
    title_re = "\*\*[一二三四五六七八九1-9](.*?)\*\*"
    segment_elements = []

    # if "---" not in lines[1]:
    #     line = " --- ".join(["|"]*num)
    #     lines.insert(1, line)
    #     print(lines)
    #
    # table_element.element = "\n".join(lines)
    # if len(table_element.element) < max_len:
    #     return [table_element]

    for idx in range(len(lines)):
        text = lines[idx].strip()

        clean_str = text.replace("|", "").strip()
        # clean_str = clean_str.replace("-", "").strip()
        if len(clean_str) == 0:
            continue

        is_title = re.findall(title_re, text)
        # 是title而且上一个也是，拼一起
        # 是title而且上一个不是，创建新的segment
        # 否则，是text，和上一个segment拼一起
        if (
                is_title
                and segment_elements
                and segment_elements[-1].type == "title"
        ):
            segment_elements[-1].element += "\n" + text
        elif (
                is_title
                or not segment_elements
        ):
            segment_elements.append(
                Element(
                    id=f"id_{node_id}_{idx}" if node_id else f"id_{idx}",
                    type="title" if is_title else "text",
                    element=text
                )
            )
        else:
            segment_elements[-1].element += "\n" + text
            segment_elements[-1].type = "text"

    segment_split_elements = []
    for element in segment_elements:
        lines = element.element.split("\n")
        num = len(lines[0].split("|"))
        if "---" not in lines[1]:
            line = " --- ".join(["|"] * (num-1))
            lines.insert(1, line)
            print(lines)
        table_header = "\n".join(lines[:2]) + "\n"

        text = "\n".join(lines)
        spans = text_split(text, max_len=max_len, paragraph_separator="\n")

        for idx, span in enumerate(spans):
            if idx > 0:
                span = table_header + span
            segment_split_elements.append(
                Element(
                    id=f"id_{element.id}_{idx}",
                    type="table_split",
                    element=span
                ))

    return segment_split_elements


def md_text_split(text_element, max_len=512):
    node_id = text_element.id
    lines = text_element.element.split("\n")
    title_re = "\*\*(.*?)\*\*"
    segment_elements = []

    for idx in range(len(lines)):
        text = lines[idx].strip()



        if len(text) == 0:
            continue

        is_title = re.findall(title_re, text)
        # 是title而且上一个也是，拼一起
        # 是title而且上一个不是，创建新的segment
        # 否则，是text，和上一个segment拼一起
        if (
                is_title
                and segment_elements
                and segment_elements[-1].type == "title"
        ):
            segment_elements[-1].element += "\n" + text
        elif (
                is_title
                or not segment_elements
        ):
            segment_elements.append(
                Element(
                    id=f"id_{node_id}_{len(segment_elements)}" if node_id else f"id_{idx}",
                    type="title" if is_title else "text",
                    element=text
                )
            )
        else:
            segment_elements[-1].element += "\n" + text
            segment_elements[-1].type = "text"

    segment_split_elements = []
    for element in segment_elements:
        spans = text_split(element.element, max_len=max_len, paragraph_separator="\n")
        for idx, span in enumerate(spans):
            segment_split_elements.append(
                Element(
                    id=f"id_{element.id}_{idx}",
                    type="text_split",
                    element=span
            ))

    return segment_split_elements


def filter_table(table_element) -> bool:
    """Filter tables."""
    table_df = md_to_df(table_element.element)

    # check if table_df is not None, has more than one row, and more than one column
    return table_df is not None and not table_df.empty and len(table_df.columns) > 1


def md_split(md_text, text_max_len=512, table_max_len=512):
    table_filters = [filter_table]
    lines = md_text.split("\n")
    currentElement = None
    node_id = 1
    title_re = "\*\*(.*?)\*\*"

    elements = []
    # Then parse the lines
    for line in lines:
        if line.startswith("```"):
            # check if this is the end of a code block
            if currentElement is not None and currentElement.type == "code":
                elements.append(currentElement)
                currentElement = None
                # if there is some text after the ``` create a text element with it
                if len(line) > 3:
                    elements.append(
                        Element(
                            id=f"id_{len(elements)}",
                            type="text",
                            element=line.lstrip("```"),
                        )
                    )

            elif line.count("```") == 2 and line[-3] != "`":
                # check if inline code block (aka have a second ``` in line but not at the end)
                if currentElement is not None:
                    elements.append(currentElement)
                currentElement = Element(
                    id=f"id_{len(elements)}",
                    type="code",
                    element=line.lstrip("```"),
                )
            elif currentElement is not None and currentElement.type == "text":
                currentElement.element += "\n" + line
            else:
                if currentElement is not None:
                    elements.append(currentElement)
                currentElement = Element(
                    id=f"id_{len(elements)}", type="text", element=line
                )

        elif currentElement is not None and currentElement.type == "code":
            currentElement.element += "\n" + line

        elif line.startswith("|"):
            if currentElement is not None and currentElement.type != "table":
                if currentElement is not None:
                    elements.append(currentElement)
                currentElement = Element(
                    id=f"id_{len(elements)}", type="table", element=line
                )
            elif currentElement is not None:
                currentElement.element += "\n" + line
            else:
                currentElement = Element(
                    id=f"id_{len(elements)}", type="table", element=line
                )
        elif re.findall(title_re, line):
            if currentElement is not None:
                elements.append(currentElement)
            currentElement = Element(
                id=f"id_{len(elements)}",
                type="title",
                element=line,
                title_level=-1,
            )
        elif line.startswith("#"):
            if currentElement is not None:
                elements.append(currentElement)
            currentElement = Element(
                id=f"id_{len(elements)}",
                type="title",
                element=line.lstrip("#"),
                title_level=len(line) - len(line.lstrip("#")),
            )
        else:
            if currentElement is not None and currentElement.type != "text":
                elements.append(currentElement)
                currentElement = Element(
                    id=f"id_{len(elements)}", type="text", element=line
                )
            elif currentElement is not None:
                currentElement.element += "\n" + line
            else:
                currentElement = Element(
                    id=f"id_{len(elements)}", type="text", element=line
                )

    if currentElement is not None:
        elements.append(currentElement)

    for idx, element in enumerate(elements):
        if element.type == "table":

            should_keep = True
            perfect_table = True

            # verify that the table (markdown) have the same number of columns on each rows
            table_lines = element.element.split("\n")
            table_columns = [len(line.split("|")) for line in table_lines]
            table_type = "table"

            # 判断是否table是个完整的表格
            header = table_lines[0].split("|")
            # print(header)
            # if "**" in header[0]:
            #     table_type = "table_start"
            # else:
            is_start = False

            if (
                    idx > 0
                    and len(header) != len(elements[idx-1].element.split("\n")[0].split("|"))
            ):
                is_start = True
                for i in range(2, len(header)):
                    if not (len(header[i].strip()) == 0 or "**" in header[i]):
                        is_start = False
                        break

            if is_start or idx == 0:
                table_type = "table_start"

            if len(set(table_columns)) > 1:
                # if the table have different number of columns on each rows, it's not a perfect table
                # we will store the raw text for such tables instead of converting them to a dataframe
                perfect_table = False

            # verify that the table (markdown) have at least 2 rows
            if len(table_lines) < 2:
                should_keep = False

            # apply the table filter, now only filter empty tables
            if should_keep and perfect_table and table_filters is not None:
                should_keep = all(tf(element) for tf in table_filters)

            # if the element is a table, convert it to a dataframe
            if should_keep:
                if perfect_table:
                    table = md_to_df(element.element)
                    elements[idx] = Element(
                        id=f"id_{node_id}_{idx}" if node_id else f"id_{idx}",
                        type=table_type,
                        element=element.element,
                        table=table,
                    )
                else:
                    # for non-perfect tables, we will store the raw text
                    # and give it a different type to differentiate it from perfect tables
                    elements[idx] = Element(
                        id=f"id_{node_id}_{idx}" if node_id else f"id_{idx}",
                        type=table_type,
                        element=element.element,
                        # table=table
                    )
            else:
                elements[idx] = Element(
                    id=f"id_{node_id}_{idx}" if node_id else f"id_{idx}",
                    type="text",
                    element=element.element,
                )
        else:
            # if the element is not a table, keep it as to text
            elements[idx] = Element(
                id=f"id_{node_id}_{idx}" if node_id else f"id_{idx}",
                type="text",
                element=element.element,
            )

    # merge consecutive text elements together for now
    merged_elements = []
    for element in elements:
        if (
                element.type == "text"
                and len(element.element.strip()) == 0
        ):
            continue
        elif (
                len(merged_elements) > 0
                and element.type == merged_elements[-1].type == "text"
        ):
            merged_elements[-1].element += "\n" + element.element

        elif (
                len(merged_elements) > 0
                and merged_elements[-1].type == "table_start"
                and element.type == "table"
        ):
            merged_elements[-1].element += "\n" + element.element
        else:
            merged_elements.append(element)


    # split max_len
    segment_split_elements = []

    for idx, element in enumerate(merged_elements):
        if element.type == "text":
            segment_split_elements.extend(md_text_split(element, text_max_len))

        elif element.type.startswith("table"):
            segment_split_elements.extend(md_table_split(element, table_max_len))
            # pass

    for idx, element in enumerate(segment_split_elements):
        print(idx+1)
        # if element.type == "table":
        #
        #     print(len(element.table))
        print(element.type)
        print(element.element)
        print(len(element.element))

        print("=========")
    return segment_split_elements


import pymysql

def insert_doc_database(cursor, conn,  doc_datas):
    sql_docs = "INSERT INTO doc_segment (doc_id, para_id, para_content, image_path) VALUES (%s, %s, %s, %s)"

    try:
        # 执行插入操作
        cursor.executemany(sql_docs, doc_datas)
        # 提交事务
        conn.commit()
        print("数据插入成功！")
    except Exception as e:
        # 发生错误时回滚事务
        print(doc_datas)
        conn.rollback()
        print("数据插入失败:", str(e))

def insert_corpus_database(cursor, conn, corpus_datas):
    sql_corpus = "INSERT INTO corpus_document (id, corpus_id, doc_name, doc_suffix, doc_content, doc_path) VALUES (%s, %s, %s, %s, %s, %s)"
    print(corpus_datas)
    try:
        # 执行插入操作
        cursor.executemany(sql_corpus, corpus_datas)
        # 提交事务
        conn.commit()
        print("数据插入成功！")
    except Exception as e:
        # 发生错误时回滚事务
        print(corpus_datas)
        conn.rollback()
        print("数据插入失败:", str(e))







