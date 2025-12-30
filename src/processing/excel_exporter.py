"""
Excel导出模块 - DeepSeek增强版
"""
import pandas as pd
import openpyxl
from openpyxl.styles import PatternFill, Font, Border, Side, Alignment
from openpyxl.utils import get_column_letter
from typing import Dict, Any, List, Optional
import logging
import os
from datetime import datetime
import re

class ExcelExporter:
    """Excel导出器 - 修复版"""
    
    def __init__(self):
        """初始化Excel导出器"""
        self.logger = logging.getLogger(__name__)
        
        # 定义颜色方案
        self.colors = {
            'header': '366092',  # 深蓝色
            'material': 'C6EFCE',  # 浅绿色
            'property': 'FFEB9C',  # 浅黄色
            'composition': 'FFC7CE',  # 浅红色
            'process': 'D9E1F2',  # 浅蓝色
            'relation': 'F2F2F2',  # 浅灰色
            'llm': 'E2EFDA',  # LLM提取的浅绿色
            'rule': 'FCE4D6',  # 规则提取的浅橙色
        }
        
        # 定义字体
        self.fonts = {
            'header': Font(name='Arial', size=11, bold=True, color='FFFFFF'),
            'normal': Font(name='Arial', size=10),
            'bold': Font(name='Arial', size=10, bold=True),
            'llm': Font(name='Arial', size=10, color='2E74B5'),  # 蓝色表示LLM
            'rule': Font(name='Arial', size=10, color='C00000'),  # 红色表示规则
        }
        
        # 边框
        self.thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # 非法字符模式
        self.illegal_char_pattern = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]')
    
    def clean_cell_value(self, value: Any) -> Any:
        """
        清理单元格值中的非法字符
        
        Args:
            value: 原始值
            
        Returns:
            清理后的值
        """
        if value is None:
            return ''
        
        # 如果是列表或字典，转换为字符串
        if isinstance(value, (list, dict)):
            try:
                value = str(value)
            except:
                value = ''
        
        # 转换为字符串进行处理
        str_value = str(value)
        
        # 移除openpyxl不允许的控制字符
        if self.illegal_char_pattern.search(str_value):
            str_value = self.illegal_char_pattern.sub(' ', str_value)
        
        # 移除其他可能的问题字符
        str_value = str_value.replace('\x0b', ' ')  # 垂直制表符
        str_value = str_value.replace('\x0c', ' ')  # 换页符
        
        # 限制字符串长度（openpyxl限制为32767字符）
        if len(str_value) > 32700:
            str_value = str_value[:32700] + "..."
        
        # 移除过多的换行符（保留一个）
        if '\n' in str_value:
            lines = str_value.split('\n')
            # 保留最多5行
            if len(lines) > 5:
                str_value = '\n'.join(lines[:5]) + '...'
        
        return str_value
    
    def export_all_data(self, entities: Dict[str, List], relations: List[Dict], 
                       llm_entities: List[Dict] = None, llm_relations: List[Dict] = None, 
                       timestamp: str = None) -> str:
        """
        导出所有数据到Excel
        
        Args:
            entities: 规则提取的实体字典
            relations: 规则提取的关系列表
            llm_entities: LLM提取的实体列表
            llm_relations: LLM提取的关系列表
            timestamp: 时间戳
            
        Returns:
            输出文件路径
        """
        try:
            if timestamp is None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            output_dir = "outputs/tables"
            os.makedirs(output_dir, exist_ok=True)
            filename = f"geopolymer_knowledge_{timestamp}.xlsx"
            filepath = os.path.join(output_dir, filename)
            
            self.logger.info(f"开始导出Excel文件: {filepath}")
            self.logger.info(f"规则实体数据: {sum(len(v) for v in entities.values())}")
            self.logger.info(f"LLM实体数据: {len(llm_entities) if llm_entities else 0}")
            self.logger.info(f"总关系数据: {len(relations)}")
            
            # 创建Excel写入器
            with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
                # 导出规则提取的实体
                self._export_rule_entities(writer, entities)
                
                # 导出LLM提取的实体
                if llm_entities:
                    self._export_llm_entities(writer, llm_entities)
                
                # 导出所有实体（合并）
                self._export_all_entities(writer, entities, llm_entities)
                
                # 导出规则提取的关系
                self._export_rule_relations(writer, relations)
                
                # 导出LLM提取的关系
                if llm_relations:
                    self._export_llm_relations(writer, llm_relations)
                
                # 导出所有关系（合并）
                self._export_all_relations(writer, relations, llm_relations)
                
                # 导出汇总统计
                self._export_summary(writer, entities, relations, llm_entities, llm_relations)
            
            # 格式化Excel文件
            self._format_excel_file(filepath)
            
            self.logger.info(f"Excel文件已导出: {filepath}")
            return filepath
            
        except Exception as e:
            self.logger.error(f"导出Excel文件时出错: {e}")
            # 尝试创建简单版本
            return self._export_simple_version(entities, relations, timestamp)
    
    def _export_simple_version(self, entities: Dict[str, List], relations: List[Dict], timestamp: str) -> str:
        """导出简化版本（备用方法）"""
        try:
            output_dir = "outputs/tables"
            os.makedirs(output_dir, exist_ok=True)
            filename = f"geopolymer_knowledge_simple_{timestamp}.xlsx"
            filepath = os.path.join(output_dir, filename)
            
            # 创建新的工作簿
            wb = openpyxl.Workbook()
            
            # 导出材料实体
            if entities.get('materials'):
                ws = wb.create_sheet('Materials')
                ws.append(['text', 'normalized_name', 'source'])
                for entity in entities['materials'][:100]:  # 限制数量
                    ws.append([
                        self.clean_cell_value(entity.get('text', '')),
                        self.clean_cell_value(entity.get('normalized_name', '')),
                        self.clean_cell_value(entity.get('source', ''))
                    ])
            
            # 导出性能实体
            if entities.get('properties'):
                ws = wb.create_sheet('Properties')
                ws.append(['property', 'value', 'unit', 'source'])
                for entity in entities['properties'][:100]:
                    ws.append([
                        self.clean_cell_value(entity.get('property', entity.get('text', ''))),
                        self.clean_cell_value(entity.get('value', '')),
                        self.clean_cell_value(entity.get('unit', '')),
                        self.clean_cell_value(entity.get('source', ''))
                    ])
            
            # 删除默认sheet
            if 'Sheet' in wb.sheetnames:
                std = wb['Sheet']
                wb.remove(std)
            
            wb.save(filepath)
            self.logger.info(f"简化版Excel文件已导出: {filepath}")
            return filepath
            
        except Exception as e:
            self.logger.error(f"导出简化版Excel文件时出错: {e}")
            return ""
    
    def _export_entities(self, writer: pd.ExcelWriter, entities: Dict[str, List]):
        """导出实体数据"""
        # 清理并转换实体数据
        cleaned_entities = {}
        
        for entity_type, entity_list in entities.items():
            cleaned_list = []
            for entity in entity_list:
                cleaned_entity = {}
                for key, value in entity.items():
                    cleaned_entity[key] = self.clean_cell_value(value)
                cleaned_list.append(cleaned_entity)
            cleaned_entities[entity_type] = cleaned_list
        
        # 材料实体
        if cleaned_entities.get('materials'):
            materials_df = pd.DataFrame(cleaned_entities['materials'])
            # 确保列顺序
            preferred_order = ['text', 'normalized_name', 'type', 'source', 'standardized']
            actual_cols = [col for col in preferred_order if col in materials_df.columns]
            other_cols = [col for col in materials_df.columns if col not in preferred_order]
            materials_df = materials_df[actual_cols + other_cols]
            materials_df.to_excel(writer, sheet_name='Materials', index=False)
        
        # 性能实体
        if cleaned_entities.get('properties'):
            properties_df = pd.DataFrame(cleaned_entities['properties'])
            preferred_order = ['property', 'text', 'normalized_name', 'value', 'unit', 'source']
            actual_cols = [col for col in preferred_order if col in properties_df.columns]
            other_cols = [col for col in properties_df.columns if col not in preferred_order]
            properties_df = properties_df[actual_cols + other_cols]
            properties_df.to_excel(writer, sheet_name='Properties', index=False)
        
        # 成分实体
        if cleaned_entities.get('compositions'):
            compositions_df = pd.DataFrame(cleaned_entities['compositions'])
            preferred_order = ['component', 'compound', 'value', 'unit', 'source']
            actual_cols = [col for col in preferred_order if col in compositions_df.columns]
            other_cols = [col for col in compositions_df.columns if col not in preferred_order]
            compositions_df = compositions_df[actual_cols + other_cols]
            compositions_df.to_excel(writer, sheet_name='Compositions', index=False)
        
        # 工艺实体
        if cleaned_entities.get('processes'):
            processes_df = pd.DataFrame(cleaned_entities['processes'])
            preferred_order = ['process', 'value', 'unit', 'source']
            actual_cols = [col for col in preferred_order if col in processes_df.columns]
            other_cols = [col for col in processes_df.columns if col not in preferred_order]
            processes_df = processes_df[actual_cols + other_cols]
            processes_df.to_excel(writer, sheet_name='Processes', index=False)
        
        # 所有实体汇总
        all_entities = []
        for entity_type, entity_list in cleaned_entities.items():
            for entity in entity_list:
                entity_record = entity.copy()
                entity_record['entity_type'] = entity_type
                all_entities.append(entity_record)
        
        if all_entities:
            all_entities_df = pd.DataFrame(all_entities)
            all_entities_df.to_excel(writer, sheet_name='All_Entities', index=False)
    
    def _export_relations(self, writer: pd.ExcelWriter, relations: List[Dict]):
        """导出关系数据"""
        if not relations:
            return
        
        # 清理关系数据
        cleaned_relations = []
        for relation in relations:
            cleaned_relation = {}
            for key, value in relation.items():
                cleaned_relation[key] = self.clean_cell_value(value)
            cleaned_relations.append(cleaned_relation)
        
        # 关系数据
        relations_df = pd.DataFrame(cleaned_relations)
        # 限制每列内容长度
        for col in relations_df.columns:
            if relations_df[col].dtype == 'object':
                relations_df[col] = relations_df[col].apply(
                    lambda x: x[:1000] + '...' if isinstance(x, str) and len(x) > 1000 else x
                )
        
        # 关键列优先
        preferred_order = ['type', 'source', 'target', 'value', 'method', 'context']
        actual_cols = [col for col in preferred_order if col in relations_df.columns]
        other_cols = [col for col in relations_df.columns if col not in preferred_order]
        relations_df = relations_df[actual_cols + other_cols]
        
        relations_df.to_excel(writer, sheet_name='Relations', index=False)
        
        # 按关系类型分组统计
        relation_types = {}
        for relation in cleaned_relations:
            rel_type = relation.get('type', 'unknown')
            if rel_type not in relation_types:
                relation_types[rel_type] = []
            relation_types[rel_type].append(relation)
        
        # 创建关系类型统计表
        stats_data = []
        for rel_type, rel_list in relation_types.items():
            stats_data.append({
                'relation_type': rel_type,
                'count': len(rel_list),
                'percentage': len(rel_list) / len(cleaned_relations) * 100 if cleaned_relations else 0
            })
        
        if stats_data:
            stats_df = pd.DataFrame(stats_data)
            stats_df.to_excel(writer, sheet_name='Relation_Stats', index=False)
    
    def _export_summary(self, writer: pd.ExcelWriter, entities: Dict[str, List], relations: List[Dict]):
        """导出汇总统计"""
        summary_data = []
        
        # 实体统计
        total_entities = sum(len(entities[k]) for k in entities.keys())
        for entity_type, entity_list in entities.items():
            summary_data.append({
                'category': 'Entities',
                'type': entity_type,
                'count': len(entity_list),
                'percentage': len(entity_list) / total_entities * 100 if total_entities > 0 else 0
            })
        
        # 关系统计
        relation_types = {}
        for relation in relations:
            rel_type = relation.get('type', 'unknown')
            relation_types[rel_type] = relation_types.get(rel_type, 0) + 1
        
        for rel_type, count in relation_types.items():
            summary_data.append({
                'category': 'Relations',
                'type': rel_type,
                'count': count,
                'percentage': count / len(relations) * 100 if relations else 0
            })
        
        summary_df = pd.DataFrame(summary_data)
        summary_df.to_excel(writer, sheet_name='Summary', index=False)
    
    def _format_excel_file(self, filepath: str):
        """格式化Excel文件"""
        try:
            wb = openpyxl.load_workbook(filepath)
            
            # 格式化每个工作表
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                self._format_worksheet(ws, sheet_name)
            
            wb.save(filepath)
            
        except Exception as e:
            self.logger.error(f"格式化Excel文件时出错: {e}")
    
    def _format_worksheet(self, ws, sheet_name: str):
        """格式化单个工作表"""
        # 设置列宽
        self._adjust_column_widths(ws)
        
        # 格式化表头
        self._format_header(ws)
        
        # 根据工作表名称应用特定格式
        if 'Material' in sheet_name:
            self._format_material_sheet(ws)
        elif 'Property' in sheet_name:
            self._format_property_sheet(ws)
        elif 'Composition' in sheet_name:
            self._format_composition_sheet(ws)
        elif 'Process' in sheet_name:
            self._format_process_sheet(ws)
        elif 'Relation' in sheet_name:
            self._format_relation_sheet(ws)
        
        # 冻结首行
        if ws.max_row > 0:
            ws.freeze_panes = 'A2'
    
    def _adjust_column_widths(self, ws):
        """调整列宽"""
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            
            for cell in column:
                try:
                    cell_length = len(str(cell.value))
                    if cell_length > max_length:
                        max_length = cell_length
                except:
                    pass
            
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width
    
    def _format_header(self, ws):
        """格式化表头"""
        if ws.max_row == 0:
            return
        
        # 获取表头行
        header_row = ws[1]
        
        # 表头填充颜色
        header_fill = PatternFill(start_color=self.colors['header'],
                                 end_color=self.colors['header'],
                                 fill_type='solid')
        
        for cell in header_row:
            cell.fill = header_fill
            cell.font = self.fonts['header']
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.border = self.thin_border
    
    def _format_material_sheet(self, ws):
        """格式化材料表"""
        # 为材料类型添加颜色
        material_fill = PatternFill(start_color=self.colors['material'],
                                   end_color=self.colors['material'],
                                   fill_type='solid')
        
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
            for cell in row:
                cell.fill = material_fill
    
    def _format_property_sheet(self, ws):
        """格式化性能表"""
        # 为性能类型添加颜色
        property_fill = PatternFill(start_color=self.colors['property'],
                                   end_color=self.colors['property'],
                                   fill_type='solid')
        
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
            for cell in row:
                cell.fill = property_fill
    
    def _format_composition_sheet(self, ws):
        """格式化成分表"""
        # 为成分类型添加颜色
        composition_fill = PatternFill(start_color=self.colors['composition'],
                                      end_color=self.colors['composition'],
                                      fill_type='solid')
        
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
            for cell in row:
                cell.fill = composition_fill
    
    def _format_process_sheet(self, ws):
        """格式化工艺表"""
        # 为工艺类型添加颜色
        process_fill = PatternFill(start_color=self.colors['process'],
                                  end_color=self.colors['process'],
                                  fill_type='solid')
        
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
            for cell in row:
                cell.fill = process_fill
    
    def _format_relation_sheet(self, ws):
        """格式化关系表"""
        # 为关系类型添加颜色编码
        if ws.max_row > 1:
            # 查找type列
            header_cells = [cell.value for cell in ws[1]]
            if 'type' in header_cells:
                type_col_idx = header_cells.index('type') + 1  # 1-based索引
                
                for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
                    if len(row) >= type_col_idx:
                        relation_cell = row[type_col_idx - 1]
                        relation_type = relation_cell.value
                        
                        if relation_type:
                            relation_type_str = str(relation_type).lower()
                            if 'property' in relation_type_str:
                                fill_color = self.colors['property']
                            elif 'composition' in relation_type_str:
                                fill_color = self.colors['composition']
                            elif 'process' in relation_type_str:
                                fill_color = self.colors['process']
                            elif 'material' in relation_type_str:
                                fill_color = self.colors['material']
                            else:
                                fill_color = self.colors['relation']
                            
                            relation_cell.fill = PatternFill(start_color=fill_color,
                                                           end_color=fill_color,
                                                           fill_type='solid')
                            
 
    def _export_rule_entities(self, writer: pd.ExcelWriter, entities: Dict[str, List]):
        """导出规则提取的实体数据"""
        # 材料实体
        if entities.get('materials'):
            materials_df = pd.DataFrame(entities['materials'])
            materials_df['extraction_method'] = 'regex'
            self._clean_and_write_df(materials_df, writer, 'Materials_Rule')
        
        # 性能实体
        if entities.get('properties'):
            properties_df = pd.DataFrame(entities['properties'])
            properties_df['extraction_method'] = 'regex'
            self._clean_and_write_df(properties_df, writer, 'Properties_Rule')
        
        # 成分实体
        if entities.get('compositions'):
            compositions_df = pd.DataFrame(entities['compositions'])
            compositions_df['extraction_method'] = 'regex'
            self._clean_and_write_df(compositions_df, writer, 'Compositions_Rule')
        
        # 工艺实体
        if entities.get('processes'):
            processes_df = pd.DataFrame(entities['processes'])
            processes_df['extraction_method'] = 'regex'
            self._clean_and_write_df(processes_df, writer, 'Processes_Rule')
    
    def _export_llm_entities(self, writer: pd.ExcelWriter, llm_entities: List[Dict]):
        """导出LLM提取的实体数据"""
        if not llm_entities:
            return
        
        # 转换为DataFrame
        llm_entities_df = pd.DataFrame(llm_entities)
        
        # 按类型分组导出
        if 'type' in llm_entities_df.columns:
            for entity_type in llm_entities_df['type'].unique():
                type_df = llm_entities_df[llm_entities_df['type'] == entity_type].copy()
                type_df['extraction_method'] = 'deepseek'
                sheet_name = f"{entity_type.capitalize()}_DeepSeek"
                self._clean_and_write_df(type_df, writer, sheet_name[:31])  # 限制sheet名称长度
        
        # 导出所有LLM实体
        llm_entities_df['extraction_method'] = 'deepseek'
        self._clean_and_write_df(llm_entities_df, writer, 'All_LLM_Entities')
    
    def _export_all_entities(self, writer: pd.ExcelWriter, entities: Dict[str, List], llm_entities: List[Dict] = None):
        """导出所有实体（合并规则和LLM）"""
        all_entities_data = []
        
        # 添加规则提取的实体
        for entity_type, entity_list in entities.items():
            for entity in entity_list:
                record = entity.copy()
                record['entity_type'] = entity_type
                record['extraction_method'] = 'regex'
                all_entities_data.append(record)
        
        # 添加LLM提取的实体
        if llm_entities:
            for entity in llm_entities:
                record = entity.copy()
                record['extraction_method'] = 'deepseek'
                all_entities_data.append(record)
        
        if all_entities_data:
            all_entities_df = pd.DataFrame(all_entities_data)
            self._clean_and_write_df(all_entities_df, writer, 'All_Entities')
    
    def _export_rule_relations(self, writer: pd.ExcelWriter, relations: List[Dict]):
        """导出规则提取的关系数据"""
        if not relations:
            return
        
        # 过滤出规则提取的关系
        rule_relations = [r for r in relations if r.get('extraction_method', '') in ['regex', 'pattern_matching', 'table_extraction', 'cooccurrence']]
        
        if rule_relations:
            relations_df = pd.DataFrame(rule_relations)
            relations_df['extraction_method'] = relations_df.get('extraction_method', 'regex')
            self._clean_and_write_df(relations_df, writer, 'Relations_Rule')
    
    def _export_llm_relations(self, writer: pd.ExcelWriter, llm_relations: List[Dict]):
        """导出LLM提取的关系数据"""
        if not llm_relations:
            return
        
        llm_relations_df = pd.DataFrame(llm_relations)
        llm_relations_df['extraction_method'] = 'deepseek'
        self._clean_and_write_df(llm_relations_df, writer, 'Relations_DeepSeek')
    
    def _export_all_relations(self, writer: pd.ExcelWriter, relations: List[Dict], llm_relations: List[Dict] = None):
        """导出所有关系（合并规则和LLM）"""
        all_relations_data = []
        
        # 添加规则提取的关系
        for relation in relations:
            record = relation.copy()
            record['extraction_method'] = record.get('extraction_method', 'regex')
            all_relations_data.append(record)
        
        # 添加LLM提取的关系
        if llm_relations:
            for relation in llm_relations:
                record = relation.copy()
                record['extraction_method'] = 'deepseek'
                all_relations_data.append(record)
        
        if all_relations_data:
            all_relations_df = pd.DataFrame(all_relations_data)
            self._clean_and_write_df(all_relations_df, writer, 'All_Relations')
    
    def _export_summary(self, writer: pd.ExcelWriter, entities: Dict[str, List], 
                       relations: List[Dict], llm_entities: List[Dict] = None, 
                       llm_relations: List[Dict] = None):
        """导出汇总统计"""
        summary_data = []
        
        # 规则实体统计
        total_rule_entities = sum(len(entities[k]) for k in entities.keys())
        for entity_type, entity_list in entities.items():
            summary_data.append({
                'category': 'Entities',
                'type': entity_type,
                'method': 'regex',
                'count': len(entity_list),
                'percentage': len(entity_list) / total_rule_entities * 100 if total_rule_entities > 0 else 0
            })
        
        # LLM实体统计
        if llm_entities:
            llm_entity_types = {}
            for entity in llm_entities:
                entity_type = entity.get('type', 'unknown')
                llm_entity_types[entity_type] = llm_entity_types.get(entity_type, 0) + 1
            
            total_llm_entities = len(llm_entities)
            for entity_type, count in llm_entity_types.items():
                summary_data.append({
                    'category': 'Entities',
                    'type': entity_type,
                    'method': 'deepseek',
                    'count': count,
                    'percentage': count / total_llm_entities * 100 if total_llm_entities > 0 else 0
                })
        
        # 关系统计
        rule_relations = [r for r in relations if r.get('extraction_method', '') != 'deepseek']
        total_rule_relations = len(rule_relations)
        
        if rule_relations:
            relation_types = {}
            for relation in rule_relations:
                rel_type = relation.get('type', 'unknown')
                relation_types[rel_type] = relation_types.get(rel_type, 0) + 1
            
            for rel_type, count in relation_types.items():
                summary_data.append({
                    'category': 'Relations',
                    'type': rel_type,
                    'method': 'regex',
                    'count': count,
                    'percentage': count / total_rule_relations * 100 if total_rule_relations > 0 else 0
                })
        
        # LLM关系统计
        if llm_relations:
            llm_relation_types = {}
            for relation in llm_relations:
                rel_type = relation.get('type', 'unknown')
                llm_relation_types[rel_type] = llm_relation_types.get(rel_type, 0) + 1
            
            total_llm_relations = len(llm_relations)
            for rel_type, count in llm_relation_types.items():
                summary_data.append({
                    'category': 'Relations',
                    'type': rel_type,
                    'method': 'deepseek',
                    'count': count,
                    'percentage': count / total_llm_relations * 100 if total_llm_relations > 0 else 0
                })
        
        if summary_data:
            summary_df = pd.DataFrame(summary_data)
            summary_df.to_excel(writer, sheet_name='Summary', index=False)
    
    def _clean_and_write_df(self, df: pd.DataFrame, writer: pd.ExcelWriter, sheet_name: str):
        """清理DataFrame并写入Excel"""
        if df.empty:
            return
        
        # 清理单元格值
        for col in df.columns:
            if df[col].dtype == 'object':
                df[col] = df[col].apply(self.clean_cell_value)
        
        # 限制字符串长度
        for col in df.columns:
            if df[col].dtype == 'object':
                df[col] = df[col].apply(
                    lambda x: x[:1000] + '...' if isinstance(x, str) and len(x) > 1000 else x
                )
        
        # 写入Excel
        df.to_excel(writer, sheet_name=sheet_name[:31], index=False)  # 限制sheet名称长度