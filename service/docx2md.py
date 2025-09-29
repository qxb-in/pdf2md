import mammoth
import shutil
import os
from llama_index.core.node_parser.relational.utils import md_to_df
from llama_index.core.node_parser.relational.base_element import (
        BaseElementNodeParser,
        Element,
    )
from llama_index.core.node_parser import SentenceSplitter
from service import markdownify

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
            # image_filename = "{}/{}.{}".format(self._docxName, self._image_number, extension)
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

    # with open("{}/{}.html".format(savepath, docxName), "w", encoding="utf-8") as html_file:
    #     html_file.write(res.value)

    if to_md:
        md = markdownify.markdownify(res.value, heading_style="ATX")

        with open("{}/{}.md".format(savepath, docxName), "w", encoding="utf-8") as md_file:
            md_file.write(md)
            return md

    return res.value

