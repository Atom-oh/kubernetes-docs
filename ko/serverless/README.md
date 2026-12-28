# AWS Lambda 개요

> **마지막 업데이트**: 2026년 12월 28일

Kubernetes workload와 함께 운영하는 AWS Lambda의 실행 방식 가운데, 동시성과 비용 모형이 달라지는 선택지를 측정 결과로 다룹니다. 실행 환경 하나가 여러 요청을 받는 방식에서는 **요청별 상태를 전역에 두지 않는 것**이 공통 전제입니다.

| 문서 | 내용 |
|------|------|
| [Lambda Web Functions의 동시성](./01-lambda-web-functions-concurrency.md) | 동시 요청 200개의 실행 환경 수, 전역 상태 결함, 요금, 점진 배포 |
| [Lambda Managed Instances의 손익분기](./02-lambda-managed-instances-break-even.md) | 평균 동시 실행으로 본 비용 비교, 429와 spillover |
