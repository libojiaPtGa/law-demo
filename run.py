# 启动入口

# 导入web服务
import uvicorn


if __name__ == "__main__":
    # reload=True 表示改代码后自动重启
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8000, reload=False)
