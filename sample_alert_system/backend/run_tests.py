#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试运行脚本

用于执行测试并生成报告的便捷脚本
"""
import os
import sys
import subprocess
import argparse
import shutil
from datetime import datetime

def run_tests(args):
    """执行测试"""
    # 确保在正确的目录下
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    # 创建测试命令
    cmd = ['pytest']
    
    # 添加测试文件或目录
    if args.test_path:
        cmd.append(args.test_path)
    
    # 添加详细程度
    if args.verbose:
        cmd.append('-v')
    
    # 添加并行测试
    if args.parallel > 1:
        cmd.extend(['-n', str(args.parallel)])
    
    # 添加测试标记过滤
    if args.mark:
        cmd.extend(['-m', args.mark])
    
    # 添加k选项过滤测试函数
    if args.keyword:
        cmd.extend(['-k', args.keyword])
    
    # 添加失败快速失败选项
    if args.maxfail > 0:
        cmd.extend(['--maxfail', str(args.maxfail)])
    
    # 添加覆盖报告
    if args.coverage:
        cmd.extend(['--cov=.'])
        if args.coverage_report:
            cmd.extend(['--cov-report', args.coverage_report])
    
    # 跳过慢测试
    if args.skip_slow:
        cmd.extend(['-m', 'not slow'])
    
    print(f"执行测试命令: {' '.join(cmd)}")
    
    try:
        # 执行测试
        result = subprocess.run(cmd, check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        
        # 输出结果
        print("\n=== 测试输出 ===")
        print(result.stdout.decode('utf-8', errors='replace'))
        
        if result.stderr:
            print("\n=== 测试错误 ===")
            print(result.stderr.decode('utf-8', errors='replace'))
        
        # 保存测试报告
        if args.save_report:
            save_test_report(result.stdout.decode('utf-8'), result.returncode)
        
        # 返回退出码
        return result.returncode
        
    except Exception as e:
        print(f"执行测试时出错: {str(e)}")
        return 1

def save_test_report(output, exit_code):
    """保存测试报告"""
    # 创建报告目录
    report_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_reports')
    os.makedirs(report_dir, exist_ok=True)
    
    # 生成报告文件名
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    status = "PASS" if exit_code == 0 else "FAIL"
    report_file = os.path.join(report_dir, f"test_report_{timestamp}_{status}.txt")
    
    # 保存报告
    with open(report_file, 'w', encoding='utf-8') as f:
        f.write(f"=== 测试报告 ===\n")
        f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"测试结果: {'通过' if exit_code == 0 else '失败'}\n")
        f.write(f"退出代码: {exit_code}\n\n")
        f.write(f"=== 测试输出 ===\n")
        f.write(output)
    
    print(f"测试报告已保存至: {report_file}")

def clean_test_artifacts():
    """清理测试生成的文件"""
    print("清理测试生成的文件...")
    
    # 清理.coverage文件
    coverage_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.coverage')
    if os.path.exists(coverage_file):
        os.remove(coverage_file)
        print(f"已删除: {coverage_file}")
    
    # 清理coverage_html_report目录
    coverage_html_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'htmlcov')
    if os.path.exists(coverage_html_dir):
        shutil.rmtree(coverage_html_dir)
        print(f"已删除目录: {coverage_html_dir}")
    
    # 清理pytest缓存
    pytest_cache_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.pytest_cache')
    if os.path.exists(pytest_cache_dir):
        shutil.rmtree(pytest_cache_dir)
        print(f"已删除目录: {pytest_cache_dir}")

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='运行Django项目测试')
    
    # 测试路径
    parser.add_argument('test_path', nargs='?', default='', help='测试文件或目录')
    
    # 测试选项
    parser.add_argument('-v', '--verbose', action='store_true', help='详细输出')
    parser.add_argument('-n', '--parallel', type=int, default=1, help='并行测试数量')
    parser.add_argument('-m', '--mark', help='测试标记过滤')
    parser.add_argument('-k', '--keyword', help='测试关键字过滤')
    parser.add_argument('--maxfail', type=int, default=0, help='失败后停止测试的数量')
    
    # 覆盖报告
    parser.add_argument('--coverage', action='store_true', help='生成覆盖率报告')
    parser.add_argument('--coverage-report', help='覆盖率报告格式')
    
    # 其他选项
    parser.add_argument('--skip-slow', action='store_true', help='跳过慢速测试')
    parser.add_argument('--save-report', action='store_true', help='保存测试报告')
    parser.add_argument('--clean', action='store_true', help='清理测试生成的文件')
    
    args = parser.parse_args()
    
    # 清理测试文件
    if args.clean:
        clean_test_artifacts()
        return 0
    
    # 执行测试
    return run_tests(args)

if __name__ == '__main__':
    sys.exit(main())
