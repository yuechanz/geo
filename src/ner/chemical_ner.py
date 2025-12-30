"""
化学实体识别模块
"""
import re
import logging
from typing import List, Dict, Any

class ChemicalNER:
    """化学实体识别器"""
    
    def __init__(self):
        """初始化化学NER"""
        self.logger = logging.getLogger(__name__)
        
        # 化学式模式
        self.chemical_patterns = [
            # 氧化物化学式
            r'SiO2',
            r'Al2O3',
            r'Fe2O3',
            r'CaO',
            r'MgO',
            r'Na2O',
            r'K2O',
            r'TiO2',
            r'P2O5',
            r'SO3',
            
            # 化合物
            r'NaOH',
            r'KOH',
            r'Na2SiO3',
            r'Ca(OH)2',
            r'CaCO3',
            
            # 离子
            r'SiO4',
            r'AlO4',
            r'Na\+',
            r'OH\-',
            r'Si\(OH\)4',
            r'Al\(OH\)4'
        ]
        
        # 化学成分模式
        self.composition_patterns = [
            r'\b\d+\.?\d*\s*±?\s*\d*\.?\d*\s*(?:wt%|mass%|%)',
            r'\b\d+\.?\d*\s*±?\s*\d*\.?\d*\s*(?:g/cm³|kg/m³)',
            r'\b\d+\.?\d*\s*±?\s*\d*\.?\d*\s*(?:MPa|GPa)',
        ]
        
        # 编译所有模式
        self.compiled_patterns = []
        for pattern in self.chemical_patterns:
            try:
                compiled = re.compile(pattern, re.IGNORECASE)
                self.compiled_patterns.append({
                    'pattern': compiled,
                    'type': 'chemical_formula'
                })
            except re.error as e:
                self.logger.warning(f"编译化学模式失败: {pattern}, 错误: {e}")
        
        for pattern in self.composition_patterns:
            try:
                compiled = re.compile(pattern, re.IGNORECASE)
                self.compiled_patterns.append({
                    'pattern': compiled,
                    'type': 'composition_value'
                })
            except re.error as e:
                self.logger.warning(f"编译成分模式失败: {pattern}, 错误: {e}")
    
    def extract_chemical_entities(self, text: str) -> List[Dict[str, Any]]:
        """
        从文本中提取化学实体
        
        Args:
            text: 输入文本
            
        Returns:
            化学实体列表
        """
        entities = []
        
        for pattern_info in self.compiled_patterns:
            pattern = pattern_info['pattern']
            entity_type = pattern_info['type']
            
            for match in pattern.finditer(text):
                entity = {
                    'text': match.group(),
                    'type': entity_type,
                    'start': match.start(),
                    'end': match.end(),
                    'context': self._get_context(text, match.start(), match.end())
                }
                entities.append(entity)
        
        return entities
    
    def _get_context(self, text: str, start: int, end: int, window: int = 50) -> str:
        """获取实体上下文"""
        context_start = max(0, start - window)
        context_end = min(len(text), end + window)
        
        context = text[context_start:context_end]
        
        # 添加省略号指示截断
        if context_start > 0:
            context = '...' + context
        if context_end < len(text):
            context = context + '...'
        
        return context