HƯỚNG DẪN ĐẶT LOGO CHO TRANG BÌA (tetouan_3zones/report_latex/assets/)

1. Logo chính thức của Đại học Bách khoa Hà Nội (khuyên dùng bản PNG nền trong suốt, màu đỏ đặc trưng #C8102E):
   - Đặt file vào đúng đường dẫn:
     tetouan_3zones/report_latex/assets/logo_hust.png

2. Cơ chế hiển thị tự động trong `sections/00_cover.tex`:
   - Khi CHƯA có file `assets/logo_hust.png`: trang bìa hiển thị khung chờ trang nhã với viền nét đứt màu đỏ/navy và vẫn biên dịch `main.pdf` bình thường.
   - Khi ĐÃ đặt file `assets/logo_hust.png`: chạy lại `.\build.ps1` ở thư mục `report_latex/`, logo ĐHBKHN sẽ tự động hiển thị trên trang bìa với chiều cao 2.8 cm.
