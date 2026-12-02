"""请求模型demo：只描述输入的参数格式"""
from pydantic import BaseModel, Field

from .core import config


class LoginIn(BaseModel):
    username: str = Field(max_length=40)
    password: str = Field(max_length=64)


class TextIn(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    text: str = Field(min_length=1, max_length=config.MAX_TEXT_CHARS)


class ChatIn(BaseModel):
    question: str = Field(min_length=1, max_length=config.MAX_QUESTION_CHARS)


class ProviderIn(BaseModel):
    provider: str
