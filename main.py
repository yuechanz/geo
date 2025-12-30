"""
碱激发地聚物知识提取系统 - DeepSeek增强版
从PDF文档中提取材料-制备工艺-性能关系，输出为Excel表格
"""
import os
import sys
import yaml
import re
import logging
import pandas as pd
from pathlib import Path
from datetime import datetime

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.pipeline import PDFParser
from src.ner import RegexNER, ChemicalNER
from src.processing import EntityNormalizer, RelationExtractor, ExcelExporter
from src.domain import GeopolymerOntology
from src.llm_extractor import DeepSeekExtractor

class GeopolymerKnowledgeExtractor:
    """碱激发地聚物知识提取系统主类 - DeepSeek增强版"""
    
    def __init__(self, config_path: str = "configs/extraction_config.yaml"):
        """
        初始化知识提取系统
        
        Args:
            config_path: 配置文件路径
        """
        # 加载配置
        self.config = self._load_config(config_path)
        
        # 设置日志
        self._setup_logging()
        
        # 初始化组件
        self._initialize_components()
        
        # 创建输出目录
        self._create_output_directories()
        
    def _load_config(self, config_path: str) -> dict:
        """加载配置文件"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            print(f"✅ 配置文件加载成功: {config_path}")
            return config
        except Exception as e:
            print(f"❌ 加载配置文件失败: {e}")
            # 返回默认配置
            return {
                'pdf_parser': {
                    'text_extraction': True,
                    'table_extraction': True
                },
                'llm': {
                    'enabled': False
                },
                'paths': {
                    'pdf_input': 'data/pdfs',
                    'output_dir': 'outputs'
                }
            }
    
    def _setup_logging(self):
        """设置日志系统"""
        log_dir = "logs"
        os.makedirs(log_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = f"{log_dir}/extraction_{timestamp}.log"
        
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        
        # 降低pdfminer相关模块的日志级别
        pdfminer_loggers = [
            'pdfminer', 'pdfminer.psparser', 'pdfminer.pdfdocument',
            'pdfminer.pdfpage', 'pdfminer.pdfinterp', 'pdfminer.converter',
            'pdfminer.cmapdb', 'pdfminer.pdfparser', 'pdfminer.pdfdevice'
        ]
        
        for logger_name in pdfminer_loggers:
            logging.getLogger(logger_name).setLevel(logging.WARNING)
        
        self.logger = logging.getLogger(__name__)
        self.logger.info("日志系统初始化完成")
    
    def _initialize_components(self):
        """初始化所有组件"""
        # PDF解析器
        self.pdf_parser = PDFParser(self.config.get('pdf_parser', {}))
        
        # 加载NER配置
        ner_config_path = "configs/ner_config.yaml"
        try:
            with open(ner_config_path, 'r', encoding='utf-8') as f:
                ner_config = yaml.safe_load(f)
            self.logger.info(f"NER配置加载成功: {ner_config_path}")
        except Exception as e:
            self.logger.warning(f"加载NER配置失败: {e}")
            ner_config = {}
        
        # NER组件
        self.regex_ner = RegexNER(ner_config.get('patterns', {}))
        self.chemical_ner = ChemicalNER()
        
        # DeepSeek提取器
        self.deepseek_extractor = None
        llm_config = self.config.get('llm', {})
        if llm_config.get('enabled', False):
            try:
                api_key = llm_config.get('api_key')
                if not api_key:
                    self.logger.warning("未配置DeepSeek API密钥，跳过LLM初始化")
                else:
                    base_url = llm_config.get('base_url', "https://api.deepseek.com")
                    model = llm_config.get('model', 'deepseek-chat')
                    self.deepseek_extractor = DeepSeekExtractor(api_key, base_url, model)
                    self.logger.info("DeepSeek提取器初始化成功")
            except Exception as e:
                self.logger.warning(f"初始化DeepSeek提取器失败: {e}")
        
        # 实体标准化器
        self.entity_normalizer = EntityNormalizer()
        
        # 关系抽取器
        self.relation_extractor = RelationExtractor()
        
        # Excel导出器
        self.excel_exporter = ExcelExporter()
        
        # 地聚物本体
        self.ontology = GeopolymerOntology()
        
        self.logger.info("所有组件初始化完成")
    
    def _create_output_directories(self):
        """创建输出目录"""
        output_dir = self.config.get('paths', {}).get('output_dir', 'outputs')
        subdirs = ['tables', 'reports', 'llm_outputs']
        
        for subdir in subdirs:
            dir_path = os.path.join(output_dir, subdir)
            os.makedirs(dir_path, exist_ok=True)
        
        self.logger.info(f"输出目录创建完成: {output_dir}")
    
    def extract_from_pdf(self, pdf_path: str) -> dict:
        """
        从单个PDF文件提取知识
        
        Args:
            pdf_path: PDF文件路径
            
        Returns:
            提取的知识字典
        """
        self.logger.info(f"开始处理PDF文件: {pdf_path}")
        
        results = {
            'file_path': pdf_path,
            'file_name': os.path.basename(pdf_path),
            'text_entities': {},
            'table_entities': {},
            'llm_entities': [],
            'llm_relations': [],
            'relations': [],
            'errors': []
        }
        
        try:
            # 1. 解析PDF
            parsed_data = self.pdf_parser.parse_pdf(pdf_path)
            results['metadata'] = parsed_data.get('metadata', {})
            
            self.logger.info(f"解析结果: {len(parsed_data.get('text', {}))} 页文本")
            self.logger.info(f"解析结果: {sum(len(tables) for tables in parsed_data.get('tables', {}).values())} 个表格")
            
            # 2. 从文本中提取实体（规则方法）
            text_entities_all = {}
            for page_num, text in parsed_data.get('text', {}).items():
                # 使用正则NER提取
                regex_entities = self.regex_ner.extract_entities(text)
                
                # 使用化学NER提取
                chemical_entities = self.chemical_ner.extract_chemical_entities(text)
                
                # 合并所有实体
                page_entities = {}
                for key, value in regex_entities.items():
                    if value:
                        page_entities[key] = value
                
                if chemical_entities:
                    page_entities['chemical'] = chemical_entities
                
                # 标准化实体
                normalized_entities = self._normalize_entities(page_entities)
                text_entities_all[page_num] = normalized_entities
            
            results['text_entities'] = text_entities_all
            
            # 3. 从表格中提取实体
            table_entities_all = {}
            for page_num, tables in parsed_data.get('tables', {}).items():
                page_table_entities = []
                
                for table_idx, table in enumerate(tables):
                    if table is not None and not table.empty:
                        # 从表格中提取实体
                        table_entities = self._extract_entities_from_table(table)
                        
                        # 标准化表格实体
                        normalized_table_entities = self._normalize_entities(table_entities)
                        
                        page_table_entities.append({
                            'table_index': table_idx,
                            'entities': normalized_table_entities
                        })
                
                if page_table_entities:
                    table_entities_all[page_num] = page_table_entities
            
            results['table_entities'] = table_entities_all
            
            # 4. 合并所有规则提取的实体
            all_rule_entities = self._merge_entities(text_entities_all, table_entities_all)
            
            # 5. 使用DeepSeek进行智能提取
            if self.deepseek_extractor and parsed_data.get('text'):
                try:
                    # 合并所有文本
                    all_text = ""
                    for page_num, text in parsed_data.get('text', {}).items():
                        all_text += f"\n\n--- Page {page_num} ---\n{text}"
                    
                    self.logger.info(f"开始DeepSeek提取，文本长度: {len(all_text)} 字符")
                    
                    # DeepSeek提取
                    llm_results = self.deepseek_extractor.extract_from_text(all_text)
                    llm_entities = llm_results.get('entities', [])
                    llm_relations = llm_results.get('relations', [])
                    
                    results['llm_entities'] = llm_entities
                    results['llm_relations'] = llm_relations
                    
                    # 标准化LLM实体
                    normalized_llm_entities = self.deepseek_extractor.normalize_llm_entities(llm_entities)
                    
                    # 合并规则提取和LLM提取的实体
                    all_entities = self._merge_rule_and_llm_entities(all_rule_entities, normalized_llm_entities)
                    
                    self.logger.info(f"DeepSeek提取完成: {len(llm_entities)} 实体, {len(llm_relations)} 关系")
                    
                except Exception as e:
                    self.logger.error(f"DeepSeek提取失败: {e}")
                    all_entities = all_rule_entities
                    results['errors'].append(f"DeepSeek提取失败: {e}")
            else:
                all_entities = all_rule_entities
            
            # 6. 抽取关系
            all_relations = []
            
            # 从文本中抽取关系（规则方法）
            for page_num, text in parsed_data.get('text', {}).items():
                page_entities = text_entities_all.get(page_num, {})
                if text and page_entities:
                    page_relations = self.relation_extractor.extract_relations_from_text(text, page_entities)
                    all_relations.extend(page_relations)
            
            # 从表格中抽取关系
            for page_num, table_list in table_entities_all.items():
                for table_info in table_list:
                    table_context = f"Page {page_num}, Table {table_info['table_index']}"
                    table_data = parsed_data['tables'][page_num][table_info['table_index']]
                    if table_data is not None and not table_data.empty:
                        table_relations = self.relation_extractor.extract_relations_from_table(
                            table_data, table_context
                        )
                        all_relations.extend(table_relations)
            
            # 添加LLM提取的关系
            if results.get('llm_relations'):
                for relation in results['llm_relations']:
                    all_relations.append({
                        'type': relation.get('type'),
                        'source': relation.get('source'),
                        'target': relation.get('target'),
                        'value': relation.get('value'),
                        'confidence': relation.get('confidence', 0.5),
                        'method': 'deepseek',
                        'extraction_method': 'deepseek',
                        'context': f"DeepSeek提取 - Segment {relation.get('segment', 0)}"
                    })
            
            results['entities'] = all_entities
            results['relations'] = all_relations
            
            # 统计信息
            material_count = len(all_entities.get('materials', []))
            property_count = len(all_entities.get('properties', []))
            composition_count = len(all_entities.get('compositions', []))
            process_count = len(all_entities.get('processes', []))
            llm_entity_count = len(results.get('llm_entities', []))
            llm_relation_count = len(results.get('llm_relations', []))
            
            self.logger.info(f"PDF处理完成: {pdf_path}")
            self.logger.info(f"提取统计: {material_count} 材料, {property_count} 性能, "
                           f"{composition_count} 成分, {process_count} 工艺")
            self.logger.info(f"DeepSeek提取统计: {llm_entity_count} 实体, {llm_relation_count} 关系")
            
        except Exception as e:
            error_msg = f"处理PDF时出错: {e}"
            self.logger.error(error_msg, exc_info=True)
            results['errors'].append(error_msg)
        
        return results
    
    def _merge_rule_and_llm_entities(self, rule_entities: dict, llm_entities: dict) -> dict:
        """
        合并规则提取和LLM提取的实体
        
        Args:
            rule_entities: 规则提取的实体
            llm_entities: LLM提取的实体
            
        Returns:
            合并后的实体字典
        """
        merged = {
            'materials': [],
            'compositions': [],
            'properties': [],
            'processes': []
        }
        
        # 合并规则提取的实体
        for entity_type in merged.keys():
            if entity_type in rule_entities:
                merged[entity_type].extend(rule_entities[entity_type])
        
        # 合并LLM提取的实体，避免重复
        for entity_type, llm_entity_list in llm_entities.items():
            if entity_type in merged:
                for llm_entity in llm_entity_list:
                    # 检查是否已存在相似实体
                    is_duplicate = False
                    for existing_entity in merged[entity_type]:
                        # 简单去重：相同类型且文本相似
                        if entity_type == 'materials':
                            if llm_entity.get('text', '').lower() == existing_entity.get('text', '').lower():
                                is_duplicate = True
                                break
                        elif llm_entity.get('property', '').lower() == existing_entity.get('property', '').lower():
                            is_duplicate = True
                            break
                    
                    if not is_duplicate:
                        merged[entity_type].append(llm_entity)
        
        return merged
    
    def _normalize_entities(self, entities: dict) -> dict:
        """
        标准化实体字典
        
        Args:
            entities: 原始实体字典
            
        Returns:
            标准化后的实体字典
        """
        normalized = {}
        
        for entity_type, entity_list in entities.items():
            if not entity_list:
                continue
                
            normalized_list = []
            for entity in entity_list:
                # 根据实体类型调用不同的标准化方法
                if entity_type == 'material':
                    norm_entity = self.entity_normalizer.normalize_material(entity)
                elif entity_type in ['property', 'material_property', 'material_property_generic']:
                    norm_entity = self.entity_normalizer.normalize_property(entity)
                elif entity_type in ['process', 'process_parameter']:
                    norm_entity = self.entity_normalizer.normalize_process(entity)
                elif entity_type in ['composition', 'chemical_composition']:
                    norm_entity = self.entity_normalizer.normalize_composition(entity)
                else:
                    norm_entity = entity.copy()  # 默认不处理
                    norm_entity['standardized'] = False
                
                # 添加来源信息
                if 'source' not in norm_entity:
                    norm_entity['source'] = 'text_extraction'
                
                normalized_list.append(norm_entity)
            
            normalized[entity_type] = normalized_list
        
        return normalized
    
    def _extract_entities_from_table(self, table: pd.DataFrame) -> dict:
        """
        从表格中提取实体
        
        Args:
            table: pandas DataFrame表格
            
        Returns:
            提取的实体字典
        """
        entities = {
            'materials': [],
            'properties': [],
            'compositions': [],
            'processes': []
        }
        
        if table is None or table.empty:
            return entities
        
        try:
            # 处理列名
            columns = [str(col).strip() for col in table.columns]
            
            # 遍历每一行
            for idx, row in table.iterrows():
                for col_idx, (col_name, cell_value) in enumerate(zip(columns, row)):
                    if pd.isna(cell_value):
                        continue
                    
                    cell_str = str(cell_value).strip()
                    if not cell_str:
                        continue
                    
                    # 判断列类型并提取实体
                    col_name_lower = col_name.lower()
                    
                    # 材料列判断
                    if any(keyword in col_name_lower for keyword in ['material', 'sample', 'composition', 'type', 'name']):
                        entity = {
                            'text': cell_str,
                            'type': 'material',
                            'source': f'table_column_{col_idx}',
                            'row': idx,
                            'column': col_name
                        }
                        entities['materials'].append(entity)
                    
                    # 性能列判断
                    elif any(keyword in col_name_lower for keyword in ['strength', 'density', 'porosity', 'absorption', 'conductivity', 'property']):
                        # 提取数值和单位
                        value, unit = self._extract_unit(cell_str)
                        
                        entity = {
                            'property': col_name,
                            'text': cell_str,
                            'value': value,
                            'unit': unit,
                            'type': 'property',
                            'source': f'table_column_{col_idx}',
                            'row': idx,
                            'column': col_name
                        }
                        entities['properties'].append(entity)
                    
                    # 工艺列判断
                    elif any(keyword in col_name_lower for keyword in ['temperature', 'time', 'ratio', 'concentration', 'pressure', 'curing']):
                        value, unit = self._extract_unit(cell_str)
                        
                        entity = {
                            'process': col_name,
                            'text': cell_str,
                            'value': value,
                            'unit': unit,
                            'type': 'process',
                            'source': f'table_column_{col_idx}',
                            'row': idx,
                            'column': col_name
                        }
                        entities['processes'].append(entity)
                    
                    # 化学成分列判断
                    elif any(compound in col_name for compound in ['SiO2', 'Al2O3', 'Fe2O3', 'CaO', 'MgO', 'Na2O', 'K2O']):
                        value, unit = self._extract_unit(cell_str)
                        
                        entity = {
                            'compound': col_name,
                            'text': cell_str,
                            'value': value,
                            'unit': unit or '%',
                            'type': 'composition',
                            'source': f'table_column_{col_idx}',
                            'row': idx,
                            'column': col_name
                        }
                        entities['compositions'].append(entity)
        
        except Exception as e:
            self.logger.error(f"提取表格实体时出错: {e}")
        
        return entities
    
    def _extract_unit(self, text: str):
        """
        从文本中提取数值和单位
        
        Args:
            text: 包含数值和单位的文本
            
        Returns:
            (value, unit) 元组
        """
        import re
        
        # 清理文本
        text = str(text).strip()
        
        # 常见单位模式
        patterns = [
            (r'([\d.]+)\s*(±\s*[\d.]+)?\s*(MPa|GPa|kPa)', 'MPa'),  # 压力单位
            (r'([\d.]+)\s*(±\s*[\d.]+)?\s*(g/cm³|g/cm3|kg/m³)', 'g/cm³'),  # 密度单位
            (r'([\d.]+)\s*(±\s*[\d.]+)?\s*%', '%'),  # 百分比
            (r'([\d.]+)\s*(±\s*[\d.]+)?\s*(°C|℃)', '°C'),  # 温度
            (r'([\d.]+)\s*(±\s*[\d.]+)?\s*(h|hours?|hrs?)', 'h'),  # 时间
            (r'([\d.]+)\s*(±\s*[\d.]+)?\s*(M|mol/L)', 'M'),  # 浓度
            (r'([\d.]+)\s*(±\s*[\d.]+)?', '')  # 纯数值
        ]
        
        for pattern, default_unit in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    value = float(match.group(1))
                    unit = match.group(3) if len(match.groups()) >= 3 else default_unit
                    return value, unit
                except ValueError:
                    continue
        
        # 如果没有匹配到模式，返回原始文本
        return text, ''

    def _merge_entities(self, text_entities: dict, table_entities: dict) -> dict:
        """
        合并文本和表格中提取的实体
        
        Args:
            text_entities: 文本实体字典
            table_entities: 表格实体字典
            
        Returns:
            合并后的实体字典
        """
        merged = {
            'materials': [],
            'properties': [],
            'compositions': [],
            'processes': []
        }
        
        # 合并文本实体
        for page_num, page_entities in text_entities.items():
            for entity_type, entity_list in page_entities.items():
                if entity_type in merged:
                    for entity in entity_list:
                        # 添加页面信息
                        entity_with_page = entity.copy()
                        entity_with_page['source'] = f'text_page_{page_num}'
                        merged[entity_type].append(entity_with_page)
        
        # 合并表格实体
        for page_num, table_list in table_entities.items():
            for table_info in table_list:
                table_entities = table_info.get('entities', {})
                table_idx = table_info.get('table_index', 0)
                
                for entity_type, entity_list in table_entities.items():
                    if entity_type in merged:
                        for entity in entity_list:
                            # 添加表格信息
                            entity_with_table = entity.copy()
                            entity_with_table['source'] = f'table_page_{page_num}_index_{table_idx}'
                            merged[entity_type].append(entity_with_table)
        
        return merged

    def extract_from_directory(self, pdf_dir: str = None) -> dict:
        """
        从目录中的所有PDF文件提取知识
        
        Args:
            pdf_dir: PDF目录路径，如果为None则使用配置中的路径
            
        Returns:
            提取结果字典
        """
        if pdf_dir is None:
            pdf_dir = self.config.get('paths', {}).get('pdf_input', 'data/pdfs')
        
        if not os.path.exists(pdf_dir):
            self.logger.error(f"PDF目录不存在: {pdf_dir}")
            return {}
        
        # 获取所有PDF文件
        pdf_files = []
        for root, dirs, files in os.walk(pdf_dir):
            for file in files:
                if file.lower().endswith('.pdf'):
                    pdf_files.append(os.path.join(root, file))
        
        self.logger.info(f"找到 {len(pdf_files)} 个PDF文件")
        
        all_results = {}
        all_entities = {
            'materials': [],
            'compositions': [],
            'properties': [],
            'processes': []
        }
        all_relations = []
        all_llm_entities = []
        all_llm_relations = []
        
        for pdf_file in pdf_files:
            pdf_path = pdf_file
            try:
                self.logger.info(f"开始处理: {os.path.basename(pdf_file)}")
                results = self.extract_from_pdf(pdf_path)
                all_results[os.path.basename(pdf_file)] = results
                
                # 合并实体和关系
                if 'entities' in results:
                    for entity_type, entity_list in results['entities'].items():
                        if entity_type in all_entities:
                            all_entities[entity_type].extend(entity_list)
                
                if 'relations' in results:
                    all_relations.extend(results['relations'])
                
                if 'llm_entities' in results:
                    all_llm_entities.extend(results['llm_entities'])
                
                if 'llm_relations' in results:
                    all_llm_relations.extend(results['llm_relations'])
                
                self.logger.info(f"完成处理: {os.path.basename(pdf_file)}")
                
            except Exception as e:
                self.logger.error(f"处理文件 {pdf_file} 时出错: {e}", exc_info=True)
                all_results[os.path.basename(pdf_file)] = {'error': str(e)}
        
        # 导出汇总结果
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        try:
            excel_path = self.excel_exporter.export_all_data(
                all_entities, all_relations, all_llm_entities, all_llm_relations, timestamp
            )
        except Exception as e:
            self.logger.error(f"导出Excel时出错: {e}")
            excel_path = ""
        
        # 打印摘要
        self._print_summary(all_entities, all_relations, all_llm_entities, 
                           all_llm_relations, excel_path, len(all_results))
        
        return {
            'all_results': all_results,
            'entities': all_entities,
            'relations': all_relations,
            'llm_entities': all_llm_entities,
            'llm_relations': all_llm_relations,
            'excel_path': excel_path
        }
    
    def _print_summary(self, entities: dict, relations: list, llm_entities: list, 
                      llm_relations: list, excel_path: str, file_count: int):
        """打印提取摘要"""
        print("\n" + "="*70)
        print("完成知识提取")
        print("="*70)
        
        print(f"\n提取统计:")
        print(f"   处理PDF文件数: {file_count}")
        print(f"   规则提取实体数: {sum(len(entities.get(k, [])) for k in entities.keys())}")
        print(f"   DeepSeek提取实体数: {len(llm_entities)}")
        print(f"   总关系数: {len(relations)}")
        print(f"   DeepSeek提取关系数: {len(llm_relations)}")
        
        print(f"\n实体类型分布:")
        for entity_type, entity_list in entities.items():
            print(f"   {entity_type}: {len(entity_list)}")
        
        if llm_entities:
            llm_entity_types = {}
            for entity in llm_entities:
                entity_type = entity.get('type', 'unknown')
                llm_entity_types[entity_type] = llm_entity_types.get(entity_type, 0) + 1
            
            print(f"\nDeepSeek实体类型分布:")
            for entity_type, count in llm_entity_types.items():
                print(f"   {entity_type}: {count}")
        
        relation_types = {}
        for rel in relations:
            rel_type = rel.get('type', 'unknown')
            relation_types[rel_type] = relation_types.get(rel_type, 0) + 1
        
        print(f"\n关系类型分布:")
        for rel_type, count in relation_types.items():
            print(f"   {rel_type}: {count}")
        
        if excel_path:
            print(f"\n输出文件:")
            print(f"   Excel文件: {excel_path}")
        else:
            print(f"\n 警告: Excel文件生成失败")
        
        print("\n" + "="*70)

def main():
    """主函数"""
    try:
        print("="*70)
        print("碱激发地聚物知识提取系统 - DeepSeek增强版")
        print("="*70)
        print("集成规则提取和DeepSeek智能提取")
        print("="*70)
        
        # 创建提取器实例
        extractor = GeopolymerKnowledgeExtractor()
        
        # 询问PDF目录
        default_pdf_dir = extractor.config.get('paths', {}).get('pdf_input', 'data/pdfs')
        print(f"\n📁 PDF目录 (默认: {default_pdf_dir}):")
        pdf_dir = input("请输入路径或直接回车使用默认值: ").strip()
        if not pdf_dir:
            pdf_dir = default_pdf_dir
        
        # 检查目录是否存在
        if not os.path.exists(pdf_dir):
            print(f"目录不存在: {pdf_dir}")
            print("请将PDF文件放入该目录，或提供正确的路径")
            return None
        
        # 检查DeepSeek配置
        llm_enabled = extractor.config.get('llm', {}).get('enabled', False)
        if llm_enabled and not extractor.deepseek_extractor:
            print("\n⚠️  警告: DeepSeek API未正确配置")
            print("请在 configs/extraction_config.yaml 中配置 api_key")
            use_llm = input("是否继续仅使用规则提取? (y/n): ").strip().lower()
            if use_llm != 'y':
                return None
        
        # 运行提取
        print("\n" + "="*70)
        print("启动知识提取流程")
        print("正在处理，请稍候...")
        results = extractor.extract_from_directory(pdf_dir)
        
        return results
        
    except Exception as e:
        print(f"程序运行出错: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    main()