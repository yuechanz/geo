"""
关系抽取模块 - 修复版
从文本中抽取实体之间的关系
"""
import re
from typing import List, Dict, Any
import logging
import pandas as pd

class RelationExtractor:
    """关系抽取器"""
    
    def __init__(self):
        """初始化关系抽取器"""
        self.logger = logging.getLogger(__name__)
        self.relation_patterns = self._compile_relation_patterns()
    
    def _compile_relation_patterns(self) -> List[Dict[str, Any]]:
        """编译关系模式"""
        patterns = [
            # A 具有 B 属性
            {
                'name': 'has_property',
                'pattern': r'(\b(?:fly ash|metakaolin|slag|geopolymer)[\w\s-]*)\s+(?:has|shows|exhibits|demonstrates)\s+(\b(?:compressive|tensile|flexural)[\w\s]*\s+strength)',
                'relation_type': 'has_property',
                'groups': ['material', 'property']
            },
            
            # A 的 B 为 C
            {
                'name': 'property_value',
                'pattern': r'(\b(?:fly ash|metakaolin|slag|geopolymer)[\w\s-]*)\s+(?:compressive|tensile|flexural|density|porosity)[\w\s]*\s+(?:is|was|of)\s+([\d.]+(?:\s*±\s*[\d.]+)?)\s*(MPa|g/cm³|%)',
                'relation_type': 'has_property_with_value',
                'groups': ['material', 'value', 'unit']
            },
            
            # A 含有 B 成分
            {
                'name': 'contains_component',
                'pattern': r'(\b(?:fly ash|metakaolin|slag)[\w\s-]*)\s+(?:contains|comprises|consists of)\s+([\d.]+(?:\s*±\s*[\d.]+)?)\s*%\s*(SiO2|Al2O3|Fe2O3|CaO)',
                'relation_type': 'contains_component',
                'groups': ['material', 'amount', 'component']
            },
            
            # 在 A 条件下，B 发生
            {
                'name': 'under_condition',
                'pattern': r'under\s+(\b(?:curing|heating|mixing)[\w\s-]*)\s+conditions?.*?(geopolymer|material|sample)\s+(\w+)',
                'relation_type': 'under_condition',
                'groups': ['condition', 'material', 'effect']
            },
            
            # A 影响 B
            {
                'name': 'affects',
                'pattern': r'(\b(?:Si/Al ratio|NaOH concentration|curing temperature)[\w\s-]*)\s+(?:affects|influences|determines)\s+(\b(?:strength|density|porosity)[\w\s-]*)',
                'relation_type': 'affects',
                'groups': ['factor', 'property']
            },
            
            # A 随 B 增加/减少
            {
                'name': 'correlates_with',
                'pattern': r'(\b(?:strength|density)[\w\s-]*)\s+(?:increases|decreases)\s+with\s+(?:increasing|decreasing)\s+(\b(?:Si/Al|NaOH concentration|curing temperature)[\w\s-]*)',
                'relation_type': 'correlates_with',
                'groups': ['property', 'factor']
            }
        ]
        
        # 编译所有模式
        compiled_patterns = []
        for pattern_info in patterns:
            try:
                compiled = re.compile(pattern_info['pattern'], re.IGNORECASE)
                pattern_info['compiled'] = compiled
                compiled_patterns.append(pattern_info)
            except re.error as e:
                self.logger.warning(f"编译关系模式失败: {pattern_info['name']}")
        
        return compiled_patterns
    
    def extract_relations_from_text(self, text: str, entities: Dict[str, List[Dict]]) -> List[Dict[str, Any]]:
        """
        从文本中抽取关系
        
        Args:
            text: 输入文本
            entities: 已识别的实体
            
        Returns:
            关系列表
        """
        relations = []
        
        # 使用模式匹配抽取关系
        for pattern_info in self.relation_patterns:
            pattern = pattern_info['compiled']
            
            for match in pattern.finditer(text):
                relation = {
                    'type': pattern_info['relation_type'],
                    'text': match.group(),
                    'groups': {},
                    'context': self._get_context(text, match.start(), match.end()),
                    'method': 'pattern_matching'
                }
                
                # 提取匹配的组
                for i, group_name in enumerate(pattern_info['groups'], 1):
                    if i <= len(match.groups()):
                        relation['groups'][group_name] = match.group(i)
                
                relations.append(relation)
        
        # 基于共现的关系抽取
        cooccurrence_relations = self._extract_cooccurrence_relations(text, entities)
        relations.extend(cooccurrence_relations)
        
        return relations
    
    def extract_relations_from_table(self, table_data: pd.DataFrame, table_context: str = "") -> List[Dict[str, Any]]:
        """
        从表格中抽取关系 - 修复版
        
        Args:
            table_data: 表格数据框
            table_context: 表格上下文描述
            
        Returns:
            关系列表
        """
        relations = []
        
        if table_data is None or table_data.empty or len(table_data.columns) < 2:
            return relations
        
        # 假设第一列是材料或样本名称
        sample_col = table_data.columns[0]
        
        # 对于每一行，创建材料与其他列之间的关系
        for idx, row in table_data.iterrows():
            # 获取样本名称
            try:
                sample_name = str(row[sample_col])
                if pd.isna(sample_name) or sample_name.lower() in ['', 'nan', 'sample', 'id']:
                    continue
            except Exception as e:
                self.logger.debug(f"跳过行 {idx}: 无法获取样本名称 - {e}")
                continue
            
            for col in table_data.columns[1:]:
                try:
                    # 获取值并检查
                    value = row[col]
                    
                    # 修复：正确处理pandas Series和NaN
                    if pd.isna(value):
                        continue
                    
                    # 转换为字符串并检查是否为空
                    str_value = str(value).strip()
                    if not str_value:
                        continue
                    
                    # 尝试解析数值
                    try:
                        if isinstance(value, (int, float)):
                            numeric_value = float(value)
                        else:
                            # 尝试从字符串中提取数值
                            num_match = re.search(r'[\d.]+', str_value)
                            if num_match:
                                numeric_value = float(num_match.group())
                            else:
                                numeric_value = None
                    except:
                        numeric_value = None
                    
                except Exception as e:
                    # 如果是Series或其他类型，跳过
                    self.logger.debug(f"跳过列 {col}: 无法处理值 - {e}")
                    continue
                
                # 尝试确定列的类型
                col_name = str(col).lower()
                
                if any(word in col_name for word in ['sio2', 'al2o3', 'fe2o3', 'cao', 'composition']):
                    relation_type = 'has_composition'
                    entity_type = 'component'
                elif any(word in col_name for word in ['strength', 'density', 'porosity', 'property']):
                    relation_type = 'has_property'
                    entity_type = 'property'
                elif any(word in col_name for word in ['temperature', 'time', 'ratio', 'condition']):
                    relation_type = 'processed_with'
                    entity_type = 'process'
                else:
                    relation_type = 'related_to'
                    entity_type = 'attribute'
                
                relation = {
                    'type': relation_type,
                    'source': sample_name,
                    'target': col,
                    'value': value,
                    'numeric_value': numeric_value,
                    'target_type': entity_type,
                    'source_type': 'material',
                    'context': table_context,
                    'method': 'table_extraction'
                }
                
                relations.append(relation)
        
        self.logger.debug(f"从表格中提取了 {len(relations)} 个关系")
        return relations
    
    def _extract_cooccurrence_relations(self, text: str, entities: Dict[str, List[Dict]]) -> List[Dict[str, Any]]:
        """
        基于共现抽取关系
        
        Args:
            text: 输入文本
            entities: 已识别的实体
            
        Returns:
            基于共现的关系
        """
        relations = []
        
        # 定义窗口大小（字符数）
        window_size = 200
        
        # 按位置对实体排序
        all_entities = []
        for entity_type, entity_list in entities.items():
            # 确保 entity_list 是列表
            if not isinstance(entity_list, list):
                self.logger.warning(f"实体类型 {entity_type} 不是列表，跳过")
                continue
                
            for entity in entity_list:
                if isinstance(entity, dict) and 'start' in entity:
                    all_entities.append({
                        'text': entity.get('text', ''),
                        'type': entity_type,
                        'start': entity['start'],
                        'end': entity['end']
                    })
        
        # 按起始位置排序
        all_entities.sort(key=lambda x: x['start'])
        
        # 在滑动窗口内查找共现实体
        for i in range(len(all_entities)):
            for j in range(i + 1, len(all_entities)):
                entity1 = all_entities[i]
                entity2 = all_entities[j]
                
                # 检查是否在同一窗口内
                if entity2['start'] - entity1['end'] <= window_size:
                    # 确定关系类型
                    relation_type = self._determine_relation_type(entity1['type'], entity2['type'])
                    
                    if relation_type:
                        # 获取上下文
                        start = min(entity1['start'], entity2['start'])
                        end = max(entity1['end'], entity2['end'])
                        context = self._get_context(text, start, end, window_size * 2)
                        
                        relation = {
                            'type': relation_type,
                            'source': entity1['text'],
                            'target': entity2['text'],
                            'source_type': entity1['type'],
                            'target_type': entity2['type'],
                            'context': context,
                            'method': 'cooccurrence'
                        }
                        
                        relations.append(relation)
        
        return relations
    
    def _determine_relation_type(self, type1: str, type2: str) -> str:
        """根据实体类型确定关系类型"""
        type_mapping = {
            ('material', 'property'): 'has_property',
            ('property', 'material'): 'property_of',
            ('material', 'component'): 'contains',
            ('component', 'material'): 'component_of',
            ('material', 'process'): 'processed_with',
            ('process', 'material'): 'process_for',
            ('process', 'property'): 'affects',
            ('property', 'process'): 'affected_by'
        }
        
        key = (type1, type2)
        if key in type_mapping:
            return type_mapping[key]
        
        # 尝试反向
        key_rev = (type2, type1)
        if key_rev in type_mapping:
            return type_mapping[key_rev]
        
        return 'related_to'
    
    def _get_context(self, text: str, start: int, end: int, window: int = 100) -> str:
        """获取上下文"""
        context_start = max(0, start - window)
        context_end = min(len(text), end + window)
        
        context = text[context_start:context_end]
        
        # 添加省略号指示截断
        if context_start > 0:
            context = '...' + context
        if context_end < len(text):
            context = context + '...'
        
        return context