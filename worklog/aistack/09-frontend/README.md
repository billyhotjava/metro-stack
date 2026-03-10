# 前端应用层设计

## 1. 概述

基于现有的 dts-platform-webapp 扩展 AI Portal 功能模块。

## 2. 新增功能模块

| 模块 | 功能 |
|------|------|
| **AI 助手** | RAG 对话、故障诊断 |
| **知识库管理** | 文档上传、向量化状态 |
| **模型市场** | 模型列表、部署管理 |
| **Prompt 工作台** | Prompt 编辑、测试 |

## 3. 技术栈

- React + TypeScript
- Ant Design
- React Query

## 4. 关键组件

```tsx
// AI 对话组件
<AIChatPanel
  onQuery={handleRAGQuery}
  onDiagnose={handleDiagnosis}
  sources={sources}
/>

// 知识库上传
<DocumentUploader
  onUpload={handleUpload}
  acceptTypes={['.pdf', '.docx']}
/>

// Prompt 编辑器
<PromptEditor
  template={prompt}
  variables={variables}
  onTest={handleTest}
/>
```

## 5. API 集成

```typescript
// api/ai.ts
export const aiApi = {
  query: (question: string) =>
    axios.post('/ai/rag/query', { question }),

  diagnose: (deviceId: string, symptom: string) =>
    axios.post('/ai/agent/diagnose', { deviceId, symptom }),

  uploadDocument: (file: File) =>
    axios.post('/ai/documents/upload', formData),
};
```

详见 [AI Portal 详细设计](./ai-portal.md)
