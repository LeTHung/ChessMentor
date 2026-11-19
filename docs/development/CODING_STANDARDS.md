# Coding standards

TypeScript strict, component PascalCase, hook useX, field API snake_case; chỉ map camelCase tại adapter có test. Python snake_case, type hints, Pydantic extra=forbid, không Any tùy tiện. Timestamp aware UTC; duration_ms; UCI làm dữ liệu, SAN để hiển thị. Frontend không chốt label.

TV1 chốt formatter/lint cho phần mới trên package upstream; TV2 ruff/pytest khi tạo backend, pin dependencies. Không thêm dependency trước khi nêu lý do/license; lockfile chỉ do một người điều phối sửa theo task. Không tạo abstraction dịch vụ khi chỉ có một implementation.

Feature builder dùng chung train/inference, thứ tự feature/version explicit. Module không đọc global store/DB ngầm. Không gửi solution_uci lên UI. [Cấu trúc](PROJECT_STRUCTURE.md), [Git](GIT_WORKFLOW.md).
