# Hướng dẫn chỉnh sửa & biên dịch Báo cáo LaTeX (`tetouan_3zones/report_latex/`)

Dự án LaTeX này được tổ chức dạng module hóa để các thành viên Nhóm 3 dễ dàng cập nhật thông tin, chèn logo ĐHBKHN và xuất bản PDF bằng MiKTeX (`xelatex`).

## 1. Cấu trúc thư mục

- `main.tex`: File gốc duy nhất để biên dịch, kết nối `preamble.tex`, `metadata.tex` và các file chương trong `sections/`.
- `metadata.tex`: Nơi chỉnh sửa nhanh tên đề tài, giảng viên hướng dẫn (`\InstructorName`), ngày tháng (`\ReportDate`) và bảng phân công 5 thành viên (`\GroupMembersTable`).
- `preamble.tex`: Cấu hình lề HUST (`left=3cm, right=2cm, top=2.5cm, bottom=2.5cm`), font `Times New Roman` + `Consolas`, bảng màu Xanh Navy (`#1B365D`) / Teal (`#176A59`), hộp `\NoteBox` và macro `\SafeFigure`.
- `assets/`: Chứa logo trang bìa (`logo_hust.png`). Chỉ cần thả file logo đỏ của ĐHBKHN vào đúng tên `assets/logo_hust.png`.
- `sections/`: Chứa từng chương tách biệt (`00_cover.tex`, `00_abstract.tex`, `01_problem.tex` ... `08_references.tex`).
- Ảnh biểu đồ được đọc trực tiếp từ `../outputs/` thông qua `\graphicspath{{../}{./assets/}}`, **không cần copy nhân bản**.

## 2. Biên dịch ra PDF

Mở PowerShell tại thư mục `tetouan_3zones/report_latex/` và chạy:

```powershell
.\build.ps1
```

Nếu muốn xóa file tạm (`.aux`, `.toc`, `.log`, `.lof`, `.lot`) trước khi biên dịch lại từ đầu:

```powershell
.\build.ps1 -Clean
```

Script sẽ tự chạy **2 lượt `xelatex`** để cập nhật đầy đủ Mục lục, Danh mục hình vẽ, Danh mục bảng biểu và mọi tham chiếu chéo, xuất kết quả ra `main.pdf`.
