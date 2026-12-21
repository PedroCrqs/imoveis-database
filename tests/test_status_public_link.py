import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import main  # noqa: E402


class TestStatusPublicLinkLifecycle(unittest.IsolatedAsyncioTestCase):
    async def test_withdraw_from_sale_clears_public_link_and_removes_drive_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            op_dir = root / "Opções Diretas"
            drive_folder = op_dir / "Casa Teste"
            drive_folder.mkdir(parents=True)
            (drive_folder / "0.jpg").write_bytes(b"img")

            local_folder = root / "local" / "imovel_42"
            local_folder.mkdir(parents=True)
            (local_folder / "0.jpg").write_bytes(b"img")

            with (
                patch.object(main, "OP_DIR_PATH", op_dir),
                patch("main.header"),
                patch("main.ok"),
                patch("main.prompt_int", return_value=42),
                patch("main.get_property", return_value={"imovelid": 42}),
                patch("main.prompt_choice", return_value="Retirado de Venda"),
                patch("main.update_status") as mock_update_status,
                patch("main.get_drive_path", return_value=drive_folder),
                patch("main.get_folder_path", return_value=local_folder),
                patch("main.update_field") as mock_update_field,
                patch("main.run_sync", new_callable=AsyncMock) as mock_sync,
                patch("main.get_drive_public_link", new_callable=AsyncMock) as mock_rclone,
            ):
                await main.handle_update_status()

            mock_update_status.assert_called_once_with(42, "Retirado de Venda")
            self.assertFalse(drive_folder.exists())
            self.assertEqual(
                (local_folder / ".drive_folder_name.txt").read_text(encoding="utf-8"),
                "Casa Teste",
            )
            mock_update_field.assert_called_once_with(42, "LinkPublico", "")
            mock_sync.assert_awaited_once_with("upload")
            mock_rclone.assert_not_awaited()

    async def test_restore_to_available_restores_folder_and_generates_public_link(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            op_dir = root / "Opções Diretas"
            op_dir.mkdir(parents=True)
            drive_folder = op_dir / "Casa Teste"

            local_folder = root / "local" / "imovel_42"
            local_folder.mkdir(parents=True)
            (local_folder / "0.jpg").write_bytes(b"img")
            (local_folder / ".drive_folder_name.txt").write_text("Casa Teste", encoding="utf-8")

            with (
                patch.object(main, "OP_DIR_PATH", op_dir),
                patch("main.header"),
                patch("main.ok"),
                patch("main.console.status", return_value=MagicMock()),
                patch("main.prompt_int", return_value=42),
                patch("main.get_property", return_value={"imovelid": 42}),
                patch("main.prompt_choice", return_value="Disponível"),
                patch("main.update_status") as mock_update_status,
                patch("main.get_drive_path", return_value=drive_folder),
                patch("main.get_folder_path", return_value=local_folder),
                patch("main.update_field") as mock_update_field,
                patch("main.run_sync", new_callable=AsyncMock) as mock_sync,
                patch(
                    "main.get_drive_public_link",
                    new_callable=AsyncMock,
                    return_value="https://drive.google.com/drive/folders/abc123",
                ) as mock_rclone,
            ):
                await main.handle_update_status()

            mock_update_status.assert_called_once_with(42, "Disponível")
            self.assertTrue(drive_folder.is_dir())
            self.assertTrue((drive_folder / "0.jpg").is_file())
            self.assertFalse((drive_folder / ".drive_folder_name.txt").exists())
            mock_sync.assert_awaited_once_with("upload")
            mock_rclone.assert_awaited_once_with("Opções Diretas/Casa Teste")
            mock_update_field.assert_called_once_with(
                42,
                "LinkPublico",
                "https://drive.google.com/drive/folders/abc123",
            )

    async def test_assign_public_link_manual_fallback(self) -> None:
        with (
            patch("main.console.status", return_value=MagicMock()),
            patch("main.get_drive_public_link", new_callable=AsyncMock, return_value=None),
            patch("main.info"),
            patch("main.ok"),
            patch("main.prompt", return_value="https://drive.google.com/manual"),
            patch("main.update_field") as mock_update_field,
        ):
            await main._assign_public_link(42, "Casa Teste")

        mock_update_field.assert_called_once_with(
            42,
            "LinkPublico",
            "https://drive.google.com/manual",
        )

    async def test_assign_public_link_skip_when_empty_manual_fallback(self) -> None:
        with (
            patch("main.console.status", return_value=MagicMock()),
            patch("main.get_drive_public_link", new_callable=AsyncMock, return_value=None),
            patch("main.info"),
            patch("main.ok"),
            patch("main.prompt", return_value=""),
            patch("main.update_field") as mock_update_field,
        ):
            await main._assign_public_link(42, "Casa Teste")

        mock_update_field.assert_not_called()
