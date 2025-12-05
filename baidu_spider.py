#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
百度搜索数据抓取工具
功能：通过百度搜索接口检索数据并保存为数据集，使用BeautifulSoup解析数据
"""

import requests
import time
import random
import json
import os
from urllib.parse import quote, unquote
from bs4 import BeautifulSoup

class BaiduSpider:
    def __init__(self):
        """初始化爬虫配置"""
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.8,zh-TW;q=0.7,zh-HK;q=0.5,en-US;q=0.3,en;q=0.2',
            'Connection': 'keep-alive',
            'Referer': 'https://www.baidu.com/',
        }
        self.timeout = 10
        self.data_dir = 'data'
        # 创建数据目录
        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir)
    
    def parse_baidu_results(self, html_content, keyword):
        """
        使用BeautifulSoup解析百度搜索结果
        :param html_content: HTML内容
        :param keyword: 搜索关键词
        :return: 解析后的结果列表
        """
        results = []
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            
            print(f"开始解析百度搜索结果，关键词: {keyword}...")
            print(f"HTML内容长度: {len(html_content)} 字符")
            
            # 保存HTML样本用于调试
            debug_html_path = f"{self.data_dir}/debug_{int(time.time())}_sample.html"
            with open(debug_html_path, 'w', encoding='utf-8') as f:
                f.write(html_content[:5000])  # 只保存前5000字符用于调试
            print(f"HTML样本已保存至: {debug_html_path}")
            
            # 打印一些页面信息用于调试
            title_tag = soup.find('title')
            title = title_tag.get_text() if title_tag else "未找到标题"
            print(f"页面标题: {title}")
            
            # 方法1：使用更精确的选择器查找标准搜索结果
            standard_results = soup.select('div.result.c-container')
            print(f"方法1 - 找到 {len(standard_results)} 个标准搜索结果")
            
            # 打印一些HTML结构用于调试
            if standard_results:
                print(f"第一个标准结果的HTML结构: {standard_results[0].prettify()[:300]}...")
            
            for i, result in enumerate(standard_results):
                try:
                    # 提取标题（优先从h3标签获取）
                    title_elem = result.select_one('h3.t')
                    if title_elem:
                        title = title_elem.get_text(strip=True)
                    else:
                        title_elem = result.select_one('a')
                        title = title_elem.get_text(strip=True) if title_elem else ""
                    
                    # 提取URL（从a标签获取）
                    url_elem = result.select_one('a')
                    url = url_elem.get('href', '') if url_elem else ''
                    
                    # 提取摘要（尝试多种可能的选择器）
                    # 方法1：标准摘要元素
                    summary_elem = result.select_one('.c-abstract, .c-span18.c-span-last, .content, .abstract')
                    summary = summary_elem.get_text(strip=True) if summary_elem else ""
                    
                    # 方法2：如果没有找到摘要，尝试查找p标签
                    if not summary:
                        p_elements = result.select('p:not([style])')
                        if p_elements:
                            # 取第一个合理长度的p标签内容
                            for p in p_elements:
                                p_text = p.get_text(strip=True)
                                if len(p_text) > 15:
                                    summary = p_text[:200]  # 限制长度
                                    break
                    
                    # 方法3：如果仍然没有摘要，尝试查找文本节点
                    if not summary:
                        # 获取所有文本内容，但过滤掉标题和链接文本
                        texts = []
                        for element in result.find_all(text=True, recursive=True):
                            parent = element.parent
                            # 排除script、style、a标签和标题标签中的文本
                            if parent and parent.name not in ['script', 'style', 'a', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
                                text = element.strip()
                                if text and len(text) > 15:
                                    texts.append(text)
                        # 合并前几个文本节点
                        if texts:
                            summary = ' '.join(texts[:3])[:200]  # 取前3个文本节点，限制长度
                    
                    # 清洗摘要
                    summary = self._clean_summary(summary, title)
                    
                    # 提取封面URL（如果有图片）
                    image_elem = result.select_one('img.general_image_pic, img')
                    cover_url = image_elem.get('src', '') if image_elem else ''
                    
                    # 数据清洗和验证
                    if self._is_valid_result(title, url, summary):
                        results.append({
                            'index': len(results) + 1,
                            'title': title,
                            'url': url,
                            'summary': summary,
                            'cover_url': cover_url,
                            'keyword': keyword
                        })
                        print(f"  解析结果 {len(results)}: 标题='{title[:50]}...'" if len(title) > 50 else f"  解析结果 {len(results)}: 标题='{title}'")
                    
                except Exception as e:
                    print(f"  解析标准结果时出错: {str(e)}")
            
            # 方法2：如果标准结果不足，尝试其他类型的结果
            if len(results) < 5:
                print("方法2 - 尝试查找其他类型的结果...")
                other_results = soup.select('div.result-op, div.result')
                print(f"  找到 {len(other_results)} 个其他类型结果")
                
                for result in other_results:
                    try:
                        # 提取标题
                        title_elem = result.select_one('h3, .t a, .op_title a')
                        title = title_elem.get_text(strip=True) if title_elem else ""
                        
                        # 提取URL
                        url_elem = result.select_one('a')
                        url = url_elem.get('href', '') if url_elem else ''
                        
                        # 提取摘要（尝试多种选择器）
                        summary_elem = result.select_one('.c-abstract, .content, .op_exactqa_s_answer, .abstract, .result-op')
                        summary = summary_elem.get_text(strip=True) if summary_elem else ""
                        
                        # 额外尝试：查找所有文本内容
                        if not summary:
                            full_text = result.get_text(separator=' ', strip=True)
                            if len(full_text) > 30:
                                summary = full_text[:200]
                        
                        # 清洗摘要
                        summary = self._clean_summary(summary, title)
                        
                        # 提取封面URL
                        image_elem = result.select_one('img')
                        cover_url = image_elem.get('src', '') if image_elem else ''
                        
                        # 数据清洗和验证，避免重复
                        if self._is_valid_result(title, url, summary) and not self._is_duplicate(results, url):
                            results.append({
                                'index': len(results) + 1,
                                'title': title,
                                'url': url,
                                'summary': summary,
                                'cover_url': cover_url,
                                'keyword': keyword
                            })
                            print(f"  解析结果 {len(results)}: 标题='{title[:50]}...'" if len(title) > 50 else f"  解析结果 {len(results)}: 标题='{title}'")
                            
                            # 达到足够数量就停止
                            if len(results) >= 10:
                                break
                        
                    except Exception as e:
                        print(f"  解析其他结果时出错: {str(e)}")
            
            # 方法3：如果仍然不足，尝试从所有链接中提取
            if len(results) < 5:
                print("方法3 - 尝试从所有链接中提取...")
                all_links = soup.select('a')
                print(f"  分析前50个链接...")
                
                for link in all_links[:50]:  # 限制数量以避免过多无用信息
                    try:
                        title = link.get_text(strip=True)
                        url = link.get('href', '')
                        
                        # 检查是否是有效的外部链接
                        if (title and len(title) > 5 and url and 
                            ('http' in url or 'https' in url) and 
                            not url.startswith('/') and 
                            not 'javascript:' in url and 
                            not self._is_duplicate(results, url)):
                            
                            # 尝试从父元素查找摘要
                            summary = ""
                            parent = link.find_parent()
                            if parent:
                                summary_elem = parent.select_one('.c-abstract, p')
                                if summary_elem:
                                    summary = summary_elem.get_text(strip=True)
                            
                            results.append({
                                'index': len(results) + 1,
                                'title': title,
                                'url': url,
                                'summary': summary,
                                'cover_url': '',
                                'keyword': keyword
                            })
                            print(f"  解析结果 {len(results)}: 标题='{title[:50]}...'" if len(title) > 50 else f"  解析结果 {len(results)}: 标题='{title}'")
                            
                            # 达到足够数量就停止
                            if len(results) >= 10:
                                break
                    except Exception:
                        pass
            
            # 过滤最终结果，确保质量
            filtered_results = [r for r in results if self._is_valid_result(r['title'], r['url'], r['summary'])]
            
            print(f"\n解析完成 - 共提取 {len(filtered_results)} 条高质量结果")
            return filtered_results
            
        except Exception as e:
            print(f"解析HTML时出错: {str(e)}")
            return []
    
    def _is_valid_result(self, title, url, summary):
        """
        验证结果是否有效（放宽验证条件以便调试）
        :param title: 标题
        :param url: URL
        :param summary: 摘要
        :return: 是否有效
        """
        # 标题长度检查 - 放宽条件
        if not title or len(title) < 2:
            return False
        
        # URL检查 - 放宽条件，允许相对路径但需要有实际内容
        if not url or (url.startswith('/') and len(url) < 5):
            return False
        
        # 过滤掉明显的导航链接和无效链接，但放宽条件
        invalid_patterns = ['javascript:', 'about:blank', '#']
        if any(pattern in url for pattern in invalid_patterns):
            return False
        
        # 标题内容过滤 - 移除过于严格的条件
        
        return True
    
    def _is_duplicate(self, results, url):
        """
        检查URL是否重复
        :param results: 现有结果列表
        :param url: 要检查的URL
        :return: 是否重复
        """
        for result in results:
            # 简单的重复检查，检查URL是否相似
            if url in result['url'] or result['url'] in url:
                return True
        return False
    
    def _clean_summary(self, summary, title):
        """
        清洗摘要内容，去除无用信息
        :param summary: 原始摘要
        :param title: 标题（用于避免重复）
        :return: 清洗后的摘要
        """
        if not summary:
            return ""
        
        # 去除JSON格式垃圾信息
        if summary.startswith('s-data:{'):
            # 尝试从JSON中提取文本内容
            try:
                # 查找文本字段
                import re
                text_matches = re.findall(r'"text":"(.*?)"', summary)
                if text_matches:
                    # 合并所有找到的文本
                    summary = ' '.join(text_matches)
                else:
                    # 如果找不到，就截取有用部分
                    start_idx = summary.find('"text":"')
                    if start_idx > 0:
                        summary = summary[start_idx+8:]
                        end_idx = summary.find('"')
                        if end_idx > 0:
                            summary = summary[:end_idx]
            except Exception:
                pass
        
        # 去除HTML标签
        import re
        summary = re.sub(r'<[^>]+>', '', summary)
        
        # 去除多余的空白字符
        summary = re.sub(r'\s+', ' ', summary).strip()
        
        # 如果摘要几乎就是标题，返回空
        if title and summary and (summary == title or len(summary) < len(title) * 1.5):
            # 只在摘要几乎与标题完全相同时才返回空
            if summary.lower().startswith(title.lower()[:10]) and len(summary) < len(title) + 20:
                return ""
        
        # 限制摘要长度
        if len(summary) > 300:
            summary = summary[:300] + '...'
        
        return summary
    
    def search_baidu(self, keyword):
        """
        执行百度搜索
        :param keyword: 搜索关键词
        :return: 搜索结果
        """
        try:
            # 添加cookie以绕过反爬机制
            self.headers['Cookie'] = 'BAIDUID=B490B5EBF6F3CD402E515D22BCDA1598:FG=1; BDORZ=B490B5EBF6F3CD402E515D22BCDA1598'
            
            # 对关键词进行URL编码
            encoded_keyword = quote(keyword)
            url = f'https://www.baidu.com/s?wd={encoded_keyword}'
            
            print(f"正在搜索关键词: {keyword}")
            print(f"请求URL: {url}")
            
            # 发送请求
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
            response.raise_for_status()  # 检查响应状态
            
            print(f"响应状态码: {response.status_code}")
            print(f"响应内容长度: {len(response.text)} 字符")
            
            # 保存原始响应
            timestamp = int(time.time())
            filename = f"{self.data_dir}/baidu_search_{timestamp}.html"
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(response.text)
            print(f"原始响应已保存至: {filename}")
            
            # 使用BeautifulSoup解析结果
            parsed_results = self.parse_baidu_results(response.text, keyword)
            
            # 提取部分信息作为结构化数据
            structured_data = {
                'keyword': keyword,
                'timestamp': timestamp,
                'url': url,
                'status_code': response.status_code,
                'headers': dict(response.headers),
                'content_length': len(response.text),
                'parsed_results_count': len(parsed_results),
                'parsed_results': parsed_results
            }
            
            # 保存结构化数据（包含解析结果）
            json_filename = f"{self.data_dir}/baidu_search_{timestamp}.json"
            with open(json_filename, 'w', encoding='utf-8') as f:
                json.dump(structured_data, f, ensure_ascii=False, indent=2)
            print(f"结构化数据已保存至: {json_filename}")
            
            # 单独保存解析后的结果为更简洁的格式
            if parsed_results:
                simple_results = []
                for item in parsed_results:
                    simple_results.append({
                        '标题': item['title'],
                        '摘要': item['summary'],
                        'URL': item['url'],
                        '封面URL': item['cover_url']
                    })
                
                parsed_filename = f"{self.data_dir}/baidu_parsed_{timestamp}.json"
                with open(parsed_filename, 'w', encoding='utf-8') as f:
                    json.dump({
                        'keyword': keyword,
                        'timestamp': timestamp,
                        'results_count': len(simple_results),
                        'results': simple_results
                    }, f, ensure_ascii=False, indent=2)
                print(f"解析后的简洁数据已保存至: {parsed_filename}")
            
            return structured_data
            
        except Exception as e:
            print(f"搜索过程中出错: {str(e)}")
            return None
    
    def fetch_gif_data(self, keyword):
        """
        获取gif数据接口信息
        :param keyword: 搜索关键词
        :return: 接口响应结果
        """
        try:
            # 对关键词进行GB2312编码模拟（百度内部使用的编码方式）
            # 注意：实际环境中可能需要更复杂的编码处理
            encoded_keyword = keyword.encode('gb2312').hex().upper().replace('00', '')
            encoded_keyword = ''.join([f'%{encoded_keyword[i:i+2]}' for i in range(0, len(encoded_keyword), 2)])
            
            # 构建gif请求URL（基于提供的示例）
            rsv_clk_extra = quote('{"type":"show","action":"gp-peopleintro-assisttext-show","tplname":"sg_kg_entity_san","srcid":51527,"ext":{"info":["人口数量","面积"],"isPc":true}}')
            
            url = f'https://sp1.baidu.com/5bU_dTmfKgQFm2e88IuM_a/w.gif?rsv_ct=84&rsv_cst=9&rsv_clk_extra={rsv_clk_extra}&q={encoded_keyword}&rsv_sid=60278_63144_66103_66109_66205_66233_66236_66164_66287_66268_66393_66460_66482_66511_66515_66529_66564_66590_66602_66615_66655_66663_66676_66697_66683_66599_66718_66725&cid=0&qid=98bae9000004b723&rsv_tn=baidu&rsv_iorr=1&rsv_ssl=1&path=https%3A//www.baidu.com/s%3Fwd%3D{quote(quote(keyword))}&rsv_did=964f67cec55267072dbb56226c411793&t={int(time.time() * 1000)}'
            
            print(f"正在请求gif接口数据，关键词: {keyword}")
            print(f"gif接口URL: {url}")
            
            # 发送请求
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
            response.raise_for_status()
            
            print(f"gif接口响应状态码: {response.status_code}")
            print(f"响应头: {dict(response.headers)}")
            
            # 保存gif接口响应信息
            timestamp = int(time.time())
            gif_data = {
                'keyword': keyword,
                'timestamp': timestamp,
                'url': url,
                'status_code': response.status_code,
                'headers': dict(response.headers),
                'content_length': len(response.content)
            }
            
            # 保存gif接口数据
            json_filename = f"{self.data_dir}/baidu_gif_{timestamp}.json"
            with open(json_filename, 'w', encoding='utf-8') as f:
                json.dump(gif_data, f, ensure_ascii=False, indent=2)
            print(f"gif接口数据已保存至: {json_filename}")
            
            return gif_data
            
        except Exception as e:
            print(f"获取gif数据过程中出错: {str(e)}")
            return None
    
    def crawl(self, keywords, delay=2):
        """
        批量爬取多个关键词
        :param keywords: 关键词列表
        :param delay: 请求间隔时间（秒）
        :return: 爬取结果列表
        """
        results = []
        all_parsed_results = []  # 用于汇总所有解析结果
        
        for keyword in keywords:
            print(f"\n========== 开始爬取关键词: {keyword} ==========")
            
            # 执行搜索
            search_result = self.search_baidu(keyword)
            if search_result:
                results.append(search_result)
                # 收集解析结果
                if 'parsed_results' in search_result:
                    for item in search_result['parsed_results']:
                        all_parsed_results.append({
                            '关键词': keyword,
                            '标题': item['title'],
                            '摘要': item['summary'],
                            'URL': item['url'],
                            '封面URL': item['cover_url']
                        })
            
            # 随机延迟避免被反爬
            wait_time = delay + random.uniform(0, 1)
            print(f"等待 {wait_time:.2f} 秒...")
            time.sleep(wait_time)
            
            # 获取gif数据
            gif_result = self.fetch_gif_data(keyword)
            if gif_result:
                results.append(gif_result)
            
            # 再次随机延迟
            wait_time = delay + random.uniform(0, 1)
            print(f"等待 {wait_time:.2f} 秒...")
            time.sleep(wait_time)
            
            print(f"========== 关键词 {keyword} 爬取完成 ==========\n")
        
        # 保存所有结果汇总
        summary_filename = f"{self.data_dir}/crawl_summary_{int(time.time())}.json"
        with open(summary_filename, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print(f"所有爬取结果汇总已保存至: {summary_filename}")
        
        # 保存汇总的解析结果（按照要求的格式）
        if all_parsed_results:
            parsed_summary_filename = f"{self.data_dir}/all_parsed_results_{int(time.time())}.json"
            with open(parsed_summary_filename, 'w', encoding='utf-8') as f:
                json.dump({
                    'total_results': len(all_parsed_results),
                    'results': all_parsed_results
                }, f, ensure_ascii=False, indent=2)
            print(f"所有解析结果汇总已保存至: {parsed_summary_filename}")
            print(f"共提取 {len(all_parsed_results)} 条有效数据")
        
        return results

def main():
    """主函数"""
    print("===== 百度搜索数据抓取工具 =====")
    
    # 创建爬虫实例
    spider = BaiduSpider()
    
    # 默认关键词列表
    default_keywords = ['成都', '北京', '上海']
    
    # 直接使用默认关键词（临时注释掉用户输入部分以便测试）
    keywords = default_keywords
    print(f"当前使用默认关键词进行测试: {', '.join(keywords)}")
    
    # 获取用户输入（已注释，用于自动化测试）
    # user_input = input(f"请输入要搜索的关键词（多个关键词用逗号分隔，默认为: {', '.join(default_keywords)}）: ")
    # if user_input.strip():
    #     keywords = [k.strip() for k in user_input.split(',')]
    # else:
    #     keywords = default_keywords
    
    print(f"将爬取的关键词: {', '.join(keywords)}")
    
    # 开始爬取
    try:
        spider.crawl(keywords, delay=3)
        print("\n===== 数据抓取完成 =====")
    except KeyboardInterrupt:
        print("\n程序被用户中断")
    except Exception as e:
        print(f"\n程序运行出错: {str(e)}")

if __name__ == "__main__":
    main()