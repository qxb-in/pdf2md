import base64
import os
def save2file(base64_str):

    if os.path.exists(base64_str):
        return base64_str
    
    try:
        base64_byte = base64_str.encode("utf-8") 
        src = base64.b64decode(base64_byte)  # 二进制
    except:
        message = "base64解码失败！"

    save_path = ""
    message = "success"
    
    if base64_str[:3]=="JVB":
        save_path = "./cache/predict.pdf"
    elif base64_str[:3]=="/9j":
        save_path = "./cache/predict.jpg"
    elif base64_str[:3]=="Qk0":
        save_path = "./cache/predict.bmp"
    elif base64_str[:3]=="iVB":
        save_path = "./cache/predict.png"
    else:
        message = "仅支持pdf、jpg、png、bmp类文件！"
        
    if save_path:
        try:
            with open(save_path, "wb") as f:
                f.write(src)
        except:
            message = "base64解码失败！"
    
    return message,save_path
    
