# tools/files_browser.py
import os
from context.usage_estimate import TokenEstimator
from tools.registry import registry

# 一次最多回傳的 token 數，避免單一檔案把上下文全部吃光
MAX_READ_TOKENS = 3000
_estimator = TokenEstimator()


def read_local_file(file_path: str, start_line: int = 1) -> str:
    """讀取本地檔案。太長時只回傳一段，並告訴模型下一段從第幾行開始。"""
    try:
        start = max(int(start_line), 1)
        if not os.path.exists(file_path):
            return f"執行失敗：找不到檔案 {file_path}"

        with open(file_path, "r", encoding="utf-8") as f:
            lines = f.read().splitlines(keepends=True)
        if start > 1 and start > len(lines):
            return f"執行失敗：檔案只有 {len(lines)} 行，沒有第 {start} 行"

        chunk, used = [], 0
        for line in lines[start - 1:]:
            tokens = _estimator.estimate_tokens(line)
            if used + tokens > MAX_READ_TOKENS:
                if not chunk:  # 單獨一行就超過上限，只給開頭
                    chunk.append(line[:MAX_READ_TOKENS] + "...[這一行太長，已截斷]\n")
                break
            chunk.append(line)
            used += tokens

        text = "".join(chunk)
        end = start - 1 + len(chunk)
        if start == 1 and end == len(lines):
            return text
        note = f"還沒讀完，請用 start_line={end + 1} 讀下一段" if end < len(lines) else "已讀到檔案結尾"
        return f"[第 {start} 到 {end} 行，共 {len(lines)} 行]\n{text}\n[{note}]"
    except Exception as e:
        return f"執行失敗：無法讀取檔案 ({str(e)})"

# 向中央註冊表報到
registry.register(
    name="read_local_file",
    schema={
        "type": "function",
        "function": {
            "name": "read_local_file",
            "description": "讀取並查看本地端電腦中的檔案內容。當需要了解程式碼或文件內容時使用此工具。必須提供正確的檔案路徑。檔案太長時會分段回傳，請依提示的 start_line 繼續讀，不要重讀同一段。",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "檔案的絕對路徑或相對路徑"
                    },
                    "start_line": {
                        "type": "integer",
                        "description": "從第幾行開始讀，預設 1"
                    }
                },
                "required": ["file_path"]
            }
        }
    },
    handler=lambda args, **kwargs: read_local_file(
        file_path=args.get("file_path", ""), start_line=args.get("start_line") or 1
    )
)