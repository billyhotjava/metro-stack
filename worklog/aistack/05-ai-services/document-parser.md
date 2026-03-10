# 文档解析详细设计

## 1. 概述

文档解析服务负责将 PDF、Word 等非结构化文档转换为结构化文本，支持后续的向量化和知识抽取。

## 2. 技术选型

| 组件 | 用途 | 说明 |
|------|------|------|
| **Marker** | PDF → Markdown | 主力解析器，保留结构 |
| **Unstructured** | 通用解析 | 备选，支持更多格式 |
| **Tesseract** | OCR | 扫描件识别 |

## 3. 服务架构

```
┌─────────────────────────────────────────────────────────────────┐
│                  Document Parser Service                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                     FastAPI Service                       │ │
│  │                                                           │ │
│  │  POST /parse          - 解析文档                          │ │
│  │  POST /parse/batch    - 批量解析                          │ │
│  │  GET  /status/{id}    - 查询状态                          │ │
│  │                                                           │ │
│  └───────────────────────────────────────────────────────────┘ │
│                              │                                  │
│                              ▼                                  │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                    Parser Factory                         │ │
│  │                                                           │ │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐      │ │
│  │  │   Marker    │  │Unstructured │  │  Tesseract  │      │ │
│  │  │  (PDF主力)  │  │  (通用)     │  │   (OCR)     │      │ │
│  │  └─────────────┘  └─────────────┘  └─────────────┘      │ │
│  │                                                           │ │
│  └───────────────────────────────────────────────────────────┘ │
│                              │                                  │
│                              ▼                                  │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                    Post Processor                         │ │
│  │                                                           │ │
│  │  • 文本清洗        • 分块策略        • 元数据提取         │ │
│  │                                                           │ │
│  └───────────────────────────────────────────────────────────┘ │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## 4. Kubernetes 部署

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: document-parser
  namespace: dts-aistack
spec:
  replicas: 2
  selector:
    matchLabels:
      app: document-parser
  template:
    metadata:
      labels:
        app: document-parser
    spec:
      containers:
      - name: parser
        image: dts-aistack/document-parser:latest
        ports:
        - containerPort: 8000
        env:
        - name: MINIO_ENDPOINT
          value: "minio:9000"
        - name: MINIO_ACCESS_KEY
          valueFrom:
            secretKeyRef:
              name: minio-credentials
              key: access-key
        - name: MINIO_SECRET_KEY
          valueFrom:
            secretKeyRef:
              name: minio-credentials
              key: secret-key
        resources:
          requests:
            memory: "4Gi"
            cpu: "2"
          limits:
            memory: "8Gi"
            cpu: "4"
        volumeMounts:
        - name: tmp
          mountPath: /tmp
      volumes:
      - name: tmp
        emptyDir:
          sizeLimit: 10Gi
```

## 5. 代码实现

### 5.1 解析器接口

```python
# parser/interface.py
from abc import ABC, abstractmethod
from typing import List, Dict, Optional
from dataclasses import dataclass

@dataclass
class ParsedDocument:
    doc_id: str
    title: str
    content: str
    pages: List[Dict]
    metadata: Dict
    tables: List[Dict]
    images: List[Dict]

@dataclass
class DocumentChunk:
    chunk_id: str
    doc_id: str
    content: str
    page_number: int
    chunk_index: int
    metadata: Dict

class DocumentParserInterface(ABC):
    @abstractmethod
    async def parse(self, file_path: str, **kwargs) -> ParsedDocument:
        pass

    @abstractmethod
    def supported_formats(self) -> List[str]:
        pass
```

### 5.2 Marker 解析器

```python
# parser/marker_parser.py
import marker
from marker.converters.pdf import PdfConverter
from marker.models import create_model_dict
from .interface import DocumentParserInterface, ParsedDocument

class MarkerParser(DocumentParserInterface):
    def __init__(self):
        self.models = create_model_dict()
        self.converter = PdfConverter(artifact_dict=self.models)

    async def parse(self, file_path: str, **kwargs) -> ParsedDocument:
        # 使用 Marker 解析 PDF
        result = self.converter(file_path)

        return ParsedDocument(
            doc_id=kwargs.get('doc_id', ''),
            title=result.metadata.get('title', ''),
            content=result.markdown,
            pages=[{
                'page_number': i+1,
                'content': page.markdown
            } for i, page in enumerate(result.pages)],
            metadata=result.metadata,
            tables=result.tables,
            images=result.images
        )

    def supported_formats(self) -> List[str]:
        return ['.pdf']
```

### 5.3 分块策略

```python
# parser/chunker.py
from typing import List
from langchain.text_splitter import RecursiveCharacterTextSplitter
from .interface import ParsedDocument, DocumentChunk

class DocumentChunker:
    def __init__(
        self,
        chunk_size: int = 512,
        chunk_overlap: int = 50,
        separators: List[str] = None
    ):
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=separators or ["\n\n", "\n", "。", ".", " "],
            length_function=len
        )

    def chunk_document(self, doc: ParsedDocument) -> List[DocumentChunk]:
        chunks = []

        for page in doc.pages:
            page_chunks = self.splitter.split_text(page['content'])

            for i, chunk_text in enumerate(page_chunks):
                chunk = DocumentChunk(
                    chunk_id=f"{doc.doc_id}_p{page['page_number']}_c{i}",
                    doc_id=doc.doc_id,
                    content=chunk_text,
                    page_number=page['page_number'],
                    chunk_index=i,
                    metadata={
                        'title': doc.title,
                        'source': doc.metadata.get('source', ''),
                        **doc.metadata
                    }
                )
                chunks.append(chunk)

        return chunks
```

### 5.4 API 服务

```python
# parser/api.py
from fastapi import FastAPI, UploadFile, File, BackgroundTasks
from typing import Optional
import uuid

app = FastAPI(title="Document Parser Service")

@app.post("/parse")
async def parse_document(
    file: UploadFile = File(...),
    chunk_size: int = 512,
    chunk_overlap: int = 50
):
    """解析单个文档"""
    doc_id = str(uuid.uuid4())

    # 保存文件到 MinIO
    file_path = await save_to_minio(file, doc_id)

    # 选择解析器
    parser = get_parser_for_file(file.filename)

    # 解析文档
    parsed_doc = await parser.parse(file_path, doc_id=doc_id)

    # 分块
    chunker = DocumentChunker(chunk_size, chunk_overlap)
    chunks = chunker.chunk_document(parsed_doc)

    # 保存结果
    await save_chunks_to_db(chunks)

    return {
        "doc_id": doc_id,
        "title": parsed_doc.title,
        "page_count": len(parsed_doc.pages),
        "chunk_count": len(chunks)
    }

@app.post("/parse/batch")
async def parse_batch(
    files: List[UploadFile] = File(...),
    background_tasks: BackgroundTasks = None
):
    """批量解析文档"""
    batch_id = str(uuid.uuid4())

    # 异步处理
    background_tasks.add_task(process_batch, batch_id, files)

    return {"batch_id": batch_id, "status": "processing"}

@app.get("/status/{batch_id}")
async def get_status(batch_id: str):
    """查询批量处理状态"""
    status = await get_batch_status(batch_id)
    return status
```

## 6. Airflow DAG 集成

```python
# dags/document_parse_dag.py
from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime

def parse_new_documents():
    """解析新上传的文档"""
    # 获取待解析文档列表
    docs = get_pending_documents()

    for doc in docs:
        # 调用解析服务
        response = requests.post(
            "http://document-parser:8000/parse",
            files={"file": open(doc['path'], 'rb')},
            data={"chunk_size": 512}
        )

        # 更新状态
        update_document_status(doc['id'], 'parsed')

with DAG(
    'document_parse',
    schedule_interval='*/30 * * * *',
    start_date=datetime(2025, 1, 1),
    catchup=False,
    tags=['ai', 'document']
) as dag:

    parse_task = PythonOperator(
        task_id='parse_documents',
        python_callable=parse_new_documents
    )
```

## 7. 最佳实践

1. **格式检测**：根据文件扩展名和 Magic Number 选择解析器
2. **错误处理**：解析失败时记录日志，支持重试
3. **并发控制**：限制同时解析的文档数量
4. **资源管理**：解析完成后清理临时文件
5. **质量检查**：验证解析结果的完整性
