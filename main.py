import os
from collections import defaultdict
import json
from sanic import Sanic
from sanic import response
from predict import predict_recover
import tempfile
import shutil
from base64_2path import base64

app = Sanic(name="recover_service")
port = int(os.environ.get('RECOVER_PORT', 5010))

@app.route("/recover/", methods=["POST"])
async def recover(request):
    """
    版面恢复服务
    :param request: {"data" : "xxxxxxxxx", "data_type" : "s3Path or base64 or filePath"}
    :return: {"status": 500, "msg": "wrong", 'data': result}
    """
    params = defaultdict()
    params.update(request.json)
    data = params['data']
    data_type = params["data_type"]
    if data_type == 'filepath':
        os.makedirs('./tmp', exist_ok=True)

        file_path = data
        temp_file_path = os.path.join('./tmp', os.path.basename(file_path))

        # 将文件复制到临时目录
        shutil.copy(file_path, temp_file_path)

        result = predict_recover(temp_file_path)
        final_result = {"status": 500, "msg": "wrong", 'data': []}
        final_result['data'] = result

        print('The markdown:', final_result)  
        return response.json(final_result)

    elif data_type == 'base64':
        _, file_path = base64(data)

        result = predict_recover(temp_file_path)
        final_result = {"status": 500, "msg": "wrong", 'data': []}
        final_result['data'] = result

        print('The markdown:', final_result)  
        return response.json(final_result)
    
    elif data_type == 's3Path':
        return response.json(final_result)
