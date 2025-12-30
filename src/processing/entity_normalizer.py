"""
实体标准化模块 - 精简版
"""
import re
import logging
from typing import Dict, Any

class EntityNormalizer:
    """实体标准化器"""
    
    def __init__(self):
        """初始化实体标准化器"""
        self.logger = logging.getLogger(__name__)
        
        # 材料标准化映射
        self.material_mapping = {
            'fly ash': 'fly_ash',
            'fa': 'fly_ash',
            'coal fly ash': 'fly_ash',
            'metakaolin': 'metakaolin',
            'mk': 'metakaolin',
            'calcined kaolin': 'metakaolin',
            'slag': 'slag',
            'ggbfs': 'slag',
            'ground granulated blast furnace slag': 'slag',
            'red mud': 'red_mud',
            'bauxite residue': 'red_mud',
            'rice husk ash': 'rice_husk_ash',
            'rha': 'rice_husk_ash',
            'silica fume': 'silica_fume',
            'sf': 'silica_fume',
            'geopolymer': 'geopolymer',
            'alkali activated': 'geopolymer'
        }
        
        # 性能参数标准化映射
        self.property_mapping = {
            'compressive strength': 'compressive_strength',
            'cs': 'compressive_strength',
            'fc': 'compressive_strength',
            'tensile strength': 'tensile_strength',
            'ts': 'tensile_strength',
            'ft': 'tensile_strength',
            'flexural strength': 'flexural_strength',
            'modulus of rupture': 'flexural_strength',
            'mor': 'flexural_strength',
            'density': 'density',
            'bulk density': 'density',
            'porosity': 'porosity',
            'total porosity': 'porosity',
            'water absorption': 'water_absorption',
            'wa': 'water_absorption',
            'thermal conductivity': 'thermal_conductivity',
            'lambda': 'thermal_conductivity',
            'k-value': 'thermal_conductivity'
        }
        
        # 工艺参数标准化映射
        self.process_mapping = {
            'curing temperature': 'curing_temperature',
            'curing time': 'curing_time',
            'liquid/solid ratio': 'liquid_solid_ratio',
            'l/s ratio': 'liquid_solid_ratio',
            'molar ratio': 'molar_ratio',
            'si/al': 'si_al_ratio',
            'na/al': 'na_al_ratio',
            'naoh concentration': 'naoh_concentration',
            'alkali concentration': 'naoh_concentration'
        }
    
    def normalize_material(self, entity: Dict[str, Any]) -> Dict[str, Any]:
        """标准化材料实体"""
        if not isinstance(entity, dict):
            return entity
        
        text = entity.get('text', '').lower()
        
        # 查找标准化名称
        normalized_name = None
        for key, value in self.material_mapping.items():
            if key in text:
                normalized_name = value
                break
        
        if normalized_name:
            entity['normalized_name'] = normalized_name
            entity['standardized'] = True
        else:
            entity['normalized_name'] = text
            entity['standardized'] = False
        
        return entity
    
    def normalize_property(self, entity: Dict[str, Any]) -> Dict[str, Any]:
        """标准化性能参数实体"""
        if not isinstance(entity, dict):
            return entity
        
        text = entity.get('text', '').lower()
        
        # 查找标准化名称
        normalized_name = None
        for key, value in self.property_mapping.items():
            if key in text:
                normalized_name = value
                break
        
        if normalized_name:
            entity['normalized_name'] = normalized_name
            entity['standardized'] = True
        else:
            entity['normalized_name'] = text
            entity['standardized'] = False
        
        # 提取数值和单位
        self._extract_property_value(entity)
        
        return entity
    
    def normalize_process(self, entity: Dict[str, Any]) -> Dict[str, Any]:
        """标准化工艺参数实体"""
        if not isinstance(entity, dict):
            return entity
        
        text = entity.get('text', '').lower()
        
        # 查找标准化名称
        normalized_name = None
        for key, value in self.process_mapping.items():
            if key in text:
                normalized_name = value
                break
        
        if normalized_name:
            entity['normalized_name'] = normalized_name
            entity['standardized'] = True
        else:
            entity['normalized_name'] = text
            entity['standardized'] = False
        
        # 提取数值和单位
        self._extract_process_value(entity)
        
        return entity
    
    def normalize_composition(self, entity: Dict[str, Any]) -> Dict[str, Any]:
        """标准化成分实体"""
        if not isinstance(entity, dict):
            return entity
        
        text = entity.get('text', '')
        
        # 提取化学成分和数值
        self._extract_composition_value(entity, text)
        
        return entity
    
    def _extract_property_value(self, entity: Dict[str, Any]):
        """从性能参数中提取数值和单位"""
        text = entity.get('text', '')
        
        # 数值和单位模式
        pattern = r'(\d+\.?\d*)\s*(±?\s*\d*\.?\d*)?\s*(MPa|GPa|g/cm³|g/cm3|%|W/m·K|W/mK|°C|℃)'
        
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            entity['value'] = float(match.group(1))
            if match.group(2):
                entity['uncertainty'] = match.group(2).strip()
            entity['unit'] = match.group(3)
    
    def _extract_process_value(self, entity: Dict[str, Any]):
        """从工艺参数中提取数值和单位"""
        text = entity.get('text', '')
        
        # 数值和单位模式
        pattern = r'(\d+\.?\d*)\s*(±?\s*\d*\.?\d*)?\s*(°C|℃|hours?|h|days?|d|minutes?|min)'
        
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            entity['value'] = float(match.group(1))
            if match.group(2):
                entity['uncertainty'] = match.group(2).strip()
            entity['unit'] = match.group(3)
    
    def _extract_composition_value(self, entity: Dict[str, Any], text: str):
        """从成分中提取化学成分和数值"""
        # 化学成分模式
        compound_pattern = r'(SiO2|Al2O3|Fe2O3|CaO|MgO|Na2O|K2O|TiO2|P2O5|SO3|LOI)'
        
        # 数值模式
        value_pattern = r'(\d+\.?\d*)\s*(±?\s*\d*\.?\d*)?\s*(wt%|mass%|%|ppm)'
        
        # 查找化合物
        compound_match = re.search(compound_pattern, text, re.IGNORECASE)
        if compound_match:
            entity['compound'] = compound_match.group(1).upper()
        
        # 查找数值
        value_match = re.search(value_pattern, text, re.IGNORECASE)
        if value_match:
            entity['value'] = float(value_match.group(1))
            if value_match.group(2):
                entity['uncertainty'] = value_match.group(2).strip()
            entity['unit'] = value_match.group(3)