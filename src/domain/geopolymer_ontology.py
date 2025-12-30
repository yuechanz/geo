"""
地聚物本体模块 - 精简版
定义地聚物领域的概念和关系
"""
import yaml
import logging
from typing import Dict, Any, List, Optional
from pathlib import Path

class GeopolymerOntology:
    """地聚物领域本体"""
    
    def __init__(self, ontology_dir: str = "data/domain_knowledge"):
        """
        初始化地聚物本体
        
        Args:
            ontology_dir: 本体文件目录
        """
        self.logger = logging.getLogger(__name__)
        self.ontology_dir = Path(ontology_dir)
        
        # 加载本体定义
        self.materials = self._load_ontology_file("materials.yaml")
        self.properties = self._load_ontology_file("properties.yaml")
        self.processes = self._load_ontology_file("processes.yaml")
        
        # 构建索引
        self._build_indexes()
    
    def _load_ontology_file(self, filename: str) -> Dict[str, Any]:
        """加载本体文件"""
        filepath = self.ontology_dir / filename
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
            self.logger.info(f"加载本体文件: {filename}")
            return data
        except Exception as e:
            self.logger.warning(f"加载本体文件失败: {filename}, 错误: {e}")
            return {}
    
    def _build_indexes(self):
        """构建索引以加速查找"""
        # 材料索引
        self.material_index = {}
        if self.materials:
            materials = self.materials.get('materials', {})
            for category, items in materials.items():
                if isinstance(items, dict):
                    for key, value in items.items():
                        self._add_to_index(self.material_index, key, value, category)
        
        # 性能参数索引
        self.property_index = {}
        if self.properties:
            properties = self.properties.get('properties', {})
            for category, items in properties.items():
                if isinstance(items, dict):
                    for key, value in items.items():
                        self._add_to_index(self.property_index, key, value, category)
        
        # 工艺参数索引
        self.process_index = {}
        if self.processes:
            processes = self.processes.get('processes', {})
            for category, items in processes.items():
                if isinstance(items, dict):
                    for key, value in items.items():
                        self._add_to_index(self.process_index, key, value, category)
    
    def _add_to_index(self, index: Dict, key: str, value: Dict, category: str):
        """添加到索引"""
        # 主键
        index[key] = {
            'category': category,
            'definition': value
        }
        
        # 别名
        aliases = value.get('aliases', [])
        for alias in aliases:
            index[alias.lower()] = {
                'category': category,
                'definition': value,
                'alias_of': key
            }
    
    def get_material_info(self, material_name: str) -> Optional[Dict[str, Any]]:
        """
        获取材料信息
        
        Args:
            material_name: 材料名称
            
        Returns:
            材料信息字典
        """
        return self.material_index.get(material_name.lower())
    
    def get_property_info(self, property_name: str) -> Optional[Dict[str, Any]]:
        """
        获取性能参数信息
        
        Args:
            property_name: 性能参数名称
            
        Returns:
            性能参数信息字典
        """
        return self.property_index.get(property_name.lower())
    
    def get_process_info(self, process_name: str) -> Optional[Dict[str, Any]]:
        """
        获取工艺参数信息
        
        Args:
            process_name: 工艺参数名称
            
        Returns:
            工艺参数信息字典
        """
        return self.process_index.get(process_name.lower())
    
    def is_valid_material(self, material_name: str) -> bool:
        """
        检查是否为有效材料
        
        Args:
            material_name: 材料名称
            
        Returns:
            是否为有效材料
        """
        return material_name.lower() in self.material_index
    
    def is_valid_property(self, property_name: str) -> bool:
        """
        检查是否为有效性能参数
        
        Args:
            property_name: 性能参数名称
            
        Returns:
            是否为有效性能参数
        """
        return property_name.lower() in self.property_index
    
    def is_valid_process(self, process_name: str) -> bool:
        """
        检查是否为有效工艺参数
        
        Args:
            process_name: 工艺参数名称
            
        Returns:
            是否为有效工艺参数
        """
        return process_name.lower() in self.process_index
    
    def get_material_categories(self) -> List[str]:
        """获取材料分类列表"""
        categories = set()
        for info in self.material_index.values():
            categories.add(info['category'])
        return list(categories)
    
    def get_property_categories(self) -> List[str]:
        """获取性能参数分类列表"""
        categories = set()
        for info in self.property_index.values():
            categories.add(info['category'])
        return list(categories)
    
    def get_process_categories(self) -> List[str]:
        """获取工艺参数分类列表"""
        categories = set()
        for info in self.process_index.values():
            categories.add(info['category'])
        return list(categories)
    
    def get_materials_by_category(self, category: str) -> List[str]:
        """
        按分类获取材料列表
        
        Args:
            category: 分类名称
            
        Returns:
            材料列表
        """
        materials = []
        for key, info in self.material_index.items():
            if info['category'] == category and 'alias_of' not in info:
                materials.append(key)
        return materials
    
    def get_properties_by_category(self, category: str) -> List[str]:
        """
        按分类获取性能参数列表
        
        Args:
            category: 分类名称
            
        Returns:
            性能参数列表
        """
        properties = []
        for key, info in self.property_index.items():
            if info['category'] == category and 'alias_of' not in info:
                properties.append(key)
        return properties
    
    def get_processes_by_category(self, category: str) -> List[str]:
        """
        按分类获取工艺参数列表
        
        Args:
            category: 分类名称
            
        Returns:
            工艺参数列表
        """
        processes = []
        for key, info in self.process_index.items():
            if info['category'] == category and 'alias_of' not in info:
                processes.append(key)
        return processes