from fastapi import FastAPI

app = FastAPI()
@app.ger("/")

async def root():
    return{"message": "Hello, world!"}