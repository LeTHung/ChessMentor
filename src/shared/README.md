# Phần dùng chung frontend

TV2 điều phối API client dùng chung tại `src/shared/api/client.ts` (nhập và re-export trực tiếp kiểu từ `contracts/types.ts`, tái sử dụng `Idempotency-Key` khi retry lỗi mạng/5xx và không retry 4xx). Không chứa logic Python, trạng thái bàn cờ toàn cục hay lời giải puzzle gửi ra client. Khi backend có OpenAPI chuẩn sẽ thay nguồn kiểu bằng types sinh tự động.
