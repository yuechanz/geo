"""
基于正则表达式的命名实体识别
"""
import re
from typing import List, Dict, Any
import logging

class RegexNER:
    """正则表达式命名实体识别器"""
    
    def __init__(self, patterns_config: Dict[str, Any]):
        """
        初始化正则NER
        
        Args:
            patterns_config: 模式配置
        """
        self.patterns = self._compile_patterns(patterns_config)
        self.logger = logging.getLogger(__name__)
    
    def _compile_patterns(self, patterns_config: Dict[str, Any]) -> Dict[str, List[re.Pattern]]:
        """编译正则表达式模式"""
        compiled_patterns = {}
        
        for entity_type, pattern_list in patterns_config.items():
            compiled_patterns[entity_type] = []
            
            for pattern_info in pattern_list:
                pattern_str = pattern_info.get('pattern', '')
                flags = re.IGNORECASE if not pattern_info.get('case_sensitive', False) else 0
                
                try:
                    compiled_pattern = re.compile(pattern_str, flags)
                    compiled_patterns[entity_type].append({
                        'pattern': compiled_pattern,
                        'name': pattern_info.get('type', ''),
                        'type': entity_type
                    })
                except re.error as e:
                    self.logger.warning(f"编译正则表达式失败: {pattern_str}, 错误: {e}")
        
        return compiled_patterns
    
    def extract_entities(self, text: str) -> Dict[str, List[Dict[str, Any]]]:
        """
        从文本中提取命名实体
        
        Args:
            text: 输入文本
            
        Returns:
            提取的命名实体
        """
        entities = {}
        
        for entity_type, pattern_list in self.patterns.items():
            entities[entity_type] = []
            
            for pattern_info in pattern_list:
                pattern = pattern_info['pattern']
                
                for match in pattern.finditer(text):
                    entity = {
                        'text': match.group(),
                        'type': entity_type,
                        'subtype': pattern_info.get('name', ''),
                        'start': match.start(),
                        'end': match.end(),
                        'context': self._get_context(text, match.start(), match.end())
                    }
                    entities[entity_type].append(entity)
        
        return entities
    
    def _get_context(self, text: str, start: int, end: int, window: int = 100) -> str:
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