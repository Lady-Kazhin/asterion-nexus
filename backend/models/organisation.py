from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base


class Client(Base):
    __tablename__ = "client"
    clientId: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String)


class Project(Base):
    __tablename__ = "project"
    projectId: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String)
    # فرض طراحی تو: هر پروژه یک کلاینت اصلی داره
    clientId: Mapped[str] = mapped_column(ForeignKey("client.clientId"))

    client = relationship("Client")
    documents = relationship("Document", back_populates="project")


class Document(Base):
    __tablename__ = "document"
    documentId: Mapped[str] = mapped_column(String, primary_key=True)
    title: Mapped[str] = mapped_column(String)
    projectId: Mapped[str] = mapped_column(ForeignKey("project.projectId"))

    project = relationship("Project", back_populates="documents")