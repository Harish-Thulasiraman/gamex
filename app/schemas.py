from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr



class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)



class VerifyCode(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^[0-9]{6}$")


class ResendCode(BaseModel):
    email: EmailStr

class Question(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    message: str = Field(min_length=1, max_length=2000)
    chat_id: int | None = None
    edit_message_id: int | None = None


class ChatOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
