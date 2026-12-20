# vault

Hidden test, regression ẩn và eval. Chủ sở hữu: Policy owner. Không bao giờ mount vào
sandbox executor. Hidden-writer chỉ được mount `hidden/<WID>/` của work item mình viết.

```
hidden/<WID>/MANIFEST.yaml          test → AC, node, check, expect_on_base, failure_signature
hidden/<WID>/files/<đường dẫn repo> test API black-box: cài cho user achrunner trong sandbox riêng (app không thấy);
                                    test unit/vitest: chép vào cây xuất mới ở sandbox khác (in-process)
regression/<WID>/                   hidden test của node đã merge (ach promote-hidden, cần event MERGED; chạy lại
                                    khi node khác merge). Lấy từ BẢN ĐÃ KHÓA lúc node bắt đầu
                                    (runtime/work/<WID>/hidden-locked/<node>/), chỉ thư mục của test được giữ, mỗi test
                                    có merged_commit. Chạy ở verify khi diff chạm cùng area (backend, frontend; db/ tính
                                    là backend) VÀ commit đang xét đã chứa merged_commit; kỳ vọng pass (WAIVER
                                    regression=<id> để bỏ). Trùng đường dẫn khác nội dung giữa các bộ là lỗi.
eval/cases/<case>/                  (P1) base_commit, contract, test của bản sửa thật
eval/golden-context/<case>.yaml     (P1) unit lẽ ra phải được nạp
eval/independent-oracle/<case>/     (P1) test mạnh hơn để đo thành công thực tế
```

Host chụp `hidden/<WID>/` một lần mỗi lần chạy (chỉ file thường, bỏ symlink; file ngoài `backend/tests/hidden/`,
`frontend/src/__hidden__/` làm lệnh dừng), rồi lint, tính digest, chạy và ghi event trên cùng bản chụp. Mọi thay
đổi ở `hidden/<WID>/` làm đổi digest: phải chạy lại `ach hidden-baseline` trước khi node bắt đầu. Khi node bắt đầu,
phần hidden áp cho node đó (test của node, node tổ tiên, test không gắn node, cùng thư mục file của chúng) bị khóa;
thêm test cho node khác không ảnh hưởng. Sửa phần đã khóa thì verify của node bị từ chối: khôi phục vault, hoặc
bắt đầu lại node bằng `ach sandbox exec <WID> --node <N> --restart` (attempt mới, nhánh mới, khóa lại).
