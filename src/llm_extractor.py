"""
LLM知识提取模块 - 使用DeepSeek API
"""
import json
import logging
from typing import Dict, List, Any, Optional
from openai import OpenAI
import tiktoken

class DeepSeekExtractor:
    """基于DeepSeek大模型的知识提取器"""
    
    def __init__(self, api_key: str = None, base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions", model: str = "deepseek-chat"):  # 修复：使用正确的API端点
        """
        初始化DeepSeek提取器
        
        Args:
            api_key: DeepSeek API密钥
            base_url: API基础URL，默认为DeepSeek官方API
            model: 模型名称
        """
        self.logger = logging.getLogger(__name__)
        self.model = model
        
        # 初始化OpenAI客户端（兼容DeepSeek API）
        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url
        )
        
        # 使用cl100k_base编码（与GPT-4相同）
        self.tokenizer = tiktoken.get_encoding("cl100k_base")
        
        # 提取提示词模板
        self.extraction_prompt = """你是一个材料科学领域的专家，专门研究碱激发地聚物。

        请从以下文本中提取关于碱激发地聚物的结构化信息：

        文本内容：
        {text}

        请提取以下类型的实体和关系：

        **实体类型：**
        1. 材料（Material）：前驱体（粉煤灰、偏高岭土、矿渣等）、激发剂（NaOH、水玻璃等）、地聚物产品
        2. 性能（Property）：力学性能（抗压强度、抗折强度等）、物理性能（密度、孔隙率等）
        3. 工艺（Process）：固化温度、时间、液固比、化学计量比、激发剂浓度
        4. 成分（Composition）：化学成分（SiO2、Al2O3、CaO等）及其含量

        **关系类型：**
        1. has_property：材料具有某种性能（如：粉煤灰基geopolymer → 抗压强度45MPa）
        2. processed_with：材料采用某种工艺制备（如：geopolymer → 80°C固化24h）
        3. contains：材料含有某种成分（如：粉煤灰 → SiO2 52%）
        4. affects：工艺参数影响性能（如：固化温度 → 抗压强度）
        5. correlation：性能之间的相关性（如：孔隙率 → 抗压强度）

        **输出格式要求（严格的JSON）：**
        {{
        "entities": [
            {{
            "type": "material|property|process|composition",
            "name": "实体名称",
            "value": "数值（如果有）",
            "unit": "单位（如果有）",
            "confidence": 0.9
            }}
        ],
        "relations": [
            {{
            "type": "关系类型",
            "source": "源实体名称",
            "target": "目标实体名称",
            "value": "关系值（如果有）",
            "confidence": 0.8
            }}
        ]
        }}

        请确保：
        1. 实体名称使用标准术语
        2. 数值和单位准确提取
        3. 只输出JSON，不要有其他文本"""
    
    def segment_text(self, text: str, max_tokens: int = 4000) -> List[str]:
        """
        将长文本分段，确保每段不超过token限制
        
        Args:
            text: 原始文本
            max_tokens: 最大token数（考虑上下文窗口）
            
        Returns:
            分段后的文本列表
        """
        # 按句子或段落分段，这里简单按段落分割
        paragraphs = text.split('\n\n')
        segments = []
        current_segment = ""
        current_tokens = 0
        
        for para in paragraphs:
            para_tokens = len(self.tokenizer.encode(para))
            
            # 如果当前段落本身超过max_tokens，则按句子进一步分割
            if para_tokens > max_tokens:
                # 进一步按句子分割
                sentences = para.split('. ')
                for sentence in sentences:
                    sentence_tokens = len(self.tokenizer.encode(sentence))
                    if current_tokens + sentence_tokens > max_tokens:
                        if current_segment:
                            segments.append(current_segment)
                        current_segment = sentence
                        current_tokens = sentence_tokens
                    else:
                        current_segment += ". " + sentence if current_segment else sentence
                        current_tokens += sentence_tokens
            else:
                if current_tokens + para_tokens > max_tokens:
                    if current_segment:
                        segments.append(current_segment)
                    current_segment = para
                    current_tokens = para_tokens
                else:
                    current_segment += "\n\n" + para if current_segment else para
                    current_tokens += para_tokens
        
        if current_segment:
            segments.append(current_segment)
        
        return segments
    
    def extract_from_text(self, text: str) -> Dict[str, Any]:
        """
        从文本中提取实体和关系
        
        Args:
            text: 输入文本
            
        Returns:
            提取结果
        """
        try:
            # 分段处理（DeepSeek上下文窗口通常为32K，但为稳定起见，我们分段）
            segments = self.segment_text(text, max_tokens=4000)
            all_entities = []
            all_relations = []
            
            for i, segment in enumerate(segments):
                self.logger.info(f"处理第{i+1}/{len(segments)}段文本，长度: {len(segment)}字符")
                
                prompt = self.extraction_prompt.format(text=segment)
                
                # 调用DeepSeek API
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "你是材料科学领域专家，请严格按照要求输出JSON格式。"},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.1,  # 低温度保证稳定性
                    max_tokens=4000,
                    response_format={"type": "json_object"}  # 确保返回JSON
                )
                
                # 解析JSON响应
                result = json.loads(response.choices[0].message.content)
                
                # 为实体添加段信息
                for entity in result.get("entities", []):
                    entity["segment"] = i
                    all_entities.append(entity)
                
                for relation in result.get("relations", []):
                    relation["segment"] = i
                    all_relations.append(relation)
                
                self.logger.info(f"第{i+1}段提取完成: {len(result.get('entities', []))} 实体, "
                               f"{len(result.get('relations', []))} 关系")
            
            return {
                "entities": all_entities,
                "relations": all_relations,
                "segment_count": len(segments)
            }
            
        except Exception as e:
            self.logger.error(f"DeepSeek提取失败: {e}")
            return {"entities": [], "relations": []}
    
    def normalize_llm_entities(self, llm_entities: List[Dict]) -> Dict[str, List]:
        """
        标准化LLM提取的实体，使其与规则提取的实体格式一致
        
        Args:
            llm_entities: LLM提取的原始实体列表
            
        Returns:
            标准化后的实体字典，按类型分组
        """
        normalized = {
            'materials': [],
            'properties': [],
            'compositions': [],
            'processes': []
        }
        
        for entity in llm_entities:
            entity_type = entity.get('type', '').lower()
            entity_name = entity.get('name', '')
            value = entity.get('value', '')
            unit = entity.get('unit', '')
            
            # 根据类型分类
            if entity_type == 'material':
                normalized_entity = {
                    'text': entity_name,
                    'name': entity_name,
                    'value': value,
                    'unit': unit,
                    'type': 'material',
                    'source': 'deepseek',
                    'confidence': entity.get('confidence', 0.5)
                }
                normalized['materials'].append(normalized_entity)
                
            elif entity_type == 'property':
                normalized_entity = {
                    'property': entity_name,
                    'text': entity_name,
                    'value': value,
                    'unit': unit,
                    'type': 'property',
                    'source': 'deepseek',
                    'confidence': entity.get('confidence', 0.5)
                }
                normalized['properties'].append(normalized_entity)
                
            elif entity_type == 'composition':
                normalized_entity = {
                    'compound': entity_name,
                    'text': entity_name,
                    'value': value,
                    'unit': unit or '%',
                    'type': 'composition',
                    'source': 'deepseek',
                    'confidence': entity.get('confidence', 0.5)
                }
                normalized['compositions'].append(normalized_entity)
                
            elif entity_type == 'process':
                normalized_entity = {
                    'process': entity_name,
                    'text': entity_name,
                    'value': value,
                    'unit': unit,
                    'type': 'process',
                    'source': 'deepseek',
                    'confidence': entity.get('confidence', 0.5)
                }
                normalized['processes'].append(normalized_entity)
        
        return normalized
