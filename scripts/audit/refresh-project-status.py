#!/usr/bin/env python3
"""Build a local evidence-linked status index. Never contact or control a phone."""
import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PIN = "67fe3c9df146f5752b3cd5c69c8e0460221a8018"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def relative(path):
    return path.relative_to(ROOT).as_posix()


PURPOSES = {
    "clk-mt6983-p0.ko": "MT6983 clock subset; baseline serves SPMI/USB, replacement adds APDMA-related parent chain; neither is a full SoC clock implementation",
    "spmi-mtk-pmif.ko": "SPMI/PMIC transport; baseline retains missing EINT dependency, replacement propagates missing IRQ by default",
    "mtk-spmi-pmic.ko": "MT6373 PMIC MFD child enumeration",
    "mt6373-regulator.ko": "MT6373 regulator provider including VUSB; does not prove measured rail voltage",
    "phy-mtk-xsphy.ko": "USB PHY implementation; vendor power-on differences remain under investigation",
    "mtu3-n2f-device-log.ko": "single selected peripheral MAC, ACM and readonly bus diagnostics; not a complete Type-C role frontend",
    "mtk_wdt.ko": "inherited-only watchdog diagnostic takeover; v12 unbooted",
    "pinctrl-mtk-v2.ko": "shared pinctrl/EINT provider for PMIF RCS and other GPIO IRQ consumers",
    "pinctrl-mt6983.ko": "MT6983 pin/register tables and chip-specific provider",
    "clk-mt6983-imp_iic_wrap.ko": "I2C wrapper gates needed by I2C main clock",
    "i2c-mt65xx.ko": "MT6983 I2C/APDMA controller; v2 preserves 30 vendor register offsets, MULTI_DMA=0xf8c",
    "mt6375.ko": "MT6375 MFD/IRQ domain supporting TCPC and ADC children",
    "kfifo_buf.ko": "real ACK IIO kfifo buffer implementation, not a stub",
    "industrialio-triggered-buffer.ko": "real ACK triggered IIO buffer implementation",
    "mt6375-adc.ko": "MT6375 ADC/IIO and SBU measurement support used by water detection",
    "pd_dbg_info.ko": "PD diagnostic helper dependency",
    "tcpc_class.ko": "TCPC class and complete PD engine with configured water-detection support",
    "tcpc_mt6375.ko": "MT6375 TCPC controller implementation; no runtime attach evidence yet",
    "tcpci_late_sync.ko": "TCPC late synchronization helper",
    "rt_pd_manager.ko": "PD/Type-C management glue; not proof the whole power or data policy is integrated",
    "mux_switch.ko": "Type-C switch/mux framework dependency",
    "extcon-mtk-usb.ko": "TCPC-to-extcon bridge; no proof that fixed MAC frontend consumes a complete role-switch chain",
}

BASELINE_DIRS = {
    "clk-mt6983-p0.ko": "top-clock-spmi-offline",
    "spmi-mtk-pmif.ko": "pmif-controller-offline",
    "mtk-spmi-pmic.ko": "mt6373-power-offline",
    "mt6373-regulator.ko": "mt6373-power-offline",
    "phy-mtk-xsphy.ko": "usb-phy-offline",
    "mtu3-n2f-device-log.ko": "mtu3-diag-offline-v11",
}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True, help="new JSON output; refuses to overwrite an existing snapshot")
    args = ap.parse_args()
    assert args.out.parent.is_dir() and not args.out.exists()
    b = ROOT / "bringup"
    p0 = b / "p0"
    acceptance_path = p0 / "wdt-single-variable-acceptance-v12.json"
    acceptance = read(acceptance_path)
    assert acceptance["all_offline_checks_passed"] and acceptance["reference_commit"] == PIN
    ref = ROOT / "ack-r1-local-build-03/reference-only"
    for name, expected in acceptance["reference_files_verified"].items():
        assert sha(ref / name) == expected, name
    old = read(b / "ramdisk-acm-offline-v11-usb0/validation.json")
    v12 = read(b / "ramdisk-acm-offline-v12-wdt-usb0/validation.json")
    assert len(old["module_load_order"]) == 6 and len(v12["module_load_order"]) == 7
    entries = []
    scanned = {}

    def add(directory, variant, group, runtime, in_v12=False, only=None, replaces=None):
        evidence = directory / "abi-check.json"
        data = scanned.setdefault(str(evidence), read(evidence))
        assert data["reference_commit"] == PIN
        assert data["reference_symvers_sha256"] == acceptance["reference_files_verified"]["Module.symvers"]
        rows = [row for row in data["modules"] if only is None or row["file"] in only]
        assert rows
        for row in rows:
            path = directory / row["file"]
            assert path.stat().st_size == row["bytes"] and sha(path) == row["sha256"], path
            assert row["btf_bytes"] > 0 and not row["signature_trailer"] and row["crc_imports"] > 0
            assert row["file"] in PURPOSES, row["file"]
            if in_v12:
                boot_row = next(x for x in v12["module_load_order"] if x["file"] == "modules/" + row["file"])
                assert boot_row["sha256"] == row["sha256"]
            entries.append({
                "file": relative(path), "module_name": row["file"], "variant": variant, "group": group,
                "purpose": PURPOSES[row["file"]], "bytes": row["bytes"], "sha256": row["sha256"],
                "crc_imports": row["crc_imports"], "module_depends": row["module_depends"],
                "abi_evidence": relative(evidence), "abi_scope": "prior ELF/import CRC verification; module bytes rehashed for this index",
                "runtime_evidence": runtime, "included_in_frozen_v12": in_v12,
                "replacement_for": replaces,
                "load_scope": "same pinned ACK 6.12 only; never a current-5.10 module; not an installation instruction"})

    for name, folder in BASELINE_DIRS.items():
        add(p0 / folder, "frozen_v11_baseline", "six_module_logging_baseline",
            "v11 saved logs show module load and selected UDC binding; USB never attached, full device functionality unverified",
            in_v12=True, only={name})
    add(b / "wdt/offline-takeover-v12", "v12_inherited_takeover", "watchdog_diagnostic",
        "not booted; no hardware takeover or reset-cause result yet", in_v12=True)
    add(p0 / "offline-candidates", "pinctrl_wrap_offline", "pinctrl_eint_i2c_wrap",
        "not included in v11/v12 and no runtime validation in this evidence set")
    add(p0 / "top-clock-peri-offline-v1", "apdma_expansion_replacement", "typec_dependency_batch",
        "not booted; replaces baseline clock subset, never load both", replaces="bringup/p0/top-clock-spmi-offline/clk-mt6983-p0.ko")
    add(p0 / "pmif-irq-offline-v2", "strict_irq_replacement", "typec_dependency_batch",
        "not booted; normal probe requires pinctrl/EINT RCS provider", replaces="bringup/p0/pmif-controller-offline/spmi-mtk-pmif.ko")
    add(p0 / "i2c-mt6375-offline-v2", "fixed_mt6983_offsets", "typec_dependency_batch", "not booted")
    add(p0 / "mt6375-adc-offline-v1", "full_iio_buffer_chain", "typec_dependency_batch", "not booted")
    add(p0 / "typec-pd-offline-v1", "full_pd_water_detection", "typec_dependency_batch", "not booted")
    assert len(entries) == 24 and len({x["module_name"] for x in entries}) == 22
    assert sum(x["included_in_frozen_v12"] for x in entries) == 7
    batch = read(p0 / "offline-batch-manifest-v2.json")
    batch_rows = [x for x in entries if x["group"] == "typec_dependency_batch"]
    assert len(batch_rows) == len(batch["modules"]) == 14
    assert sum(x["crc_imports"] for x in batch_rows) == 586
    for row in batch["modules"]:
        assert any(x["module_name"] == row["file"] and x["sha256"] == row["sha256"] for x in batch_rows)
    boot = ROOT / acceptance["candidate"]["file"]
    assert sha(boot) == acceptance["candidate"]["sha256"]
    for row in acceptance["unchanged_v11_images"]:
        assert sha(ROOT / row["file"]) == row["sha256"]
    for which, folder in [(0, "live-v11-usb0-20261207-0638"), (1, "live-v11-usb1-20261207-0650")]:
        result = read(p0 / folder / "result.json")
        log = p0 / folder / "console-ramoops-0.log"
        # Hash keys differ between generations; use the independent shared audit's exact log identities.
        audit = read(p0 / "usb-shared-dependency-audit-v12.json")
        evidence = audit["saved_v11_evidence"][which]
        assert sha(log) == evidence["sha256"]
    config_text = (ref / "kernel.config").read_text()
    config = {}
    for line in config_text.splitlines():
        if line.startswith("CONFIG_") and "=" in line:
            key, value = line.split("=", 1)
            config[key] = value
    keys = ["CONFIG_SCSI_UFSHCD", "CONFIG_SCSI_UFSHCD_PLATFORM", "CONFIG_SCSI_UFS_CRYPTO",
            "CONFIG_ANDROID_BINDER_IPC", "CONFIG_ANDROID_BINDERFS", "CONFIG_ANDROID_BINDER_DEVICES",
            "CONFIG_SECURITY_SELINUX", "CONFIG_EXT4_FS", "CONFIG_F2FS_FS", "CONFIG_EROFS_FS",
            "CONFIG_BLK_DEV_DM", "CONFIG_DM_VERITY", "CONFIG_DM_SNAPSHOT", "CONFIG_DM_USER", "CONFIG_DM_DEFAULT_KEY",
            "CONFIG_FS_ENCRYPTION", "CONFIG_IOMMU_API", "CONFIG_DMABUF_HEAPS"]
    config_evidence = {key: config.get(key, "not enabled or not declared in this snapshot") for key in keys}
    hardware_keys = ["CONFIG_SCSI_UFS_MEDIATEK", "CONFIG_PHY_MTK_UFS", "CONFIG_MTK_IOMMU", "CONFIG_DRM_MEDIATEK"]
    hardware_config = {key: config.get(key, "not enabled or not declared in this snapshot") for key in hardware_keys}
    module_inventory = read(ROOT / "module-audit.json")["summary"]
    result = {
        "generated_at_local": datetime.now().astimezone().isoformat(timespec="seconds"),
        "scope": "local project navigation and pinned evidence index; no device access or build/flash actions",
        "device_contacted": False, "project_name": "N2F MT6983 ACK/GKI 6.12 bring-up",
        "route": "ACK 6.12 plus stock vendor DT; not upstream-only mainline, not Android boot complete",
        "reference_commit": PIN, "reference_symvers_sha256": acceptance["reference_files_verified"]["Module.symvers"],
        "current_candidate": acceptance["candidate"], "current_candidate_device_tested": False,
        "catalog_counts": {"artifact_variants": len(entries), "unique_module_filenames": len({x["module_name"] for x in entries}),
                           "v11_baseline_artifacts": 6, "v12_included_artifacts": 7,
                           "pinctrl_and_wrap_offline_artifacts": 3, "typec_batch_artifacts": 14,
                           "typec_batch_new_filenames": 12, "typec_batch_replacement_variants": 2},
        "catalog_limits": "curated selected baseline and follow-up candidates; not every historical .ko or every module needed by Android; counts are not a completion percentage",
        "modules": entries, "android_framework_config_evidence": config_evidence,
        "hardware_specific_config_snapshot": hardware_config,
        "config_limits": "enabled frameworks and source version recognition do not prove this phone's controller/PHY/clock/power/secure-firmware paths work; external DDK candidates are separate",
        "stock_inventory_evidence": {"file": "module-audit.json", "sha256": sha(ROOT / "module-audit.json"),
                                     "normal_entries": module_inventory["normal_entries"],
                                     "normal_unique_modules": module_inventory["normal_unique_modules"],
                                     "meaning": "captured stock load-list inventory, not 215 mandatory ports or 215 working 6.12 drivers"},
        "navigation": [
            "00-项目入口与接续.md", "01-模块状态与安卓启动路线.md",
            "bringup/p0/v12-WDT单变量离线验收记录-20261207.md",
            "bringup/p0/wdt-single-variable-acceptance-v12.json",
            "bringup/p0/usb-shared-dependency-audit-v12.json",
            "bringup/p0/offline-batch-manifest-v2.json",
            "bringup/p0/i2c-typec-batch-audit-v1.json",
            "bringup/p0/pmif-irq-parent-audit-v1.json",
            "bringup/p0/live-v11-usb0-20261207-0638/result.json",
            "bringup/p0/live-v11-usb1-20261207-0650/result.json"],
        "do_not_mix": ["clock baseline and APDMA-expanded clock replacement",
                       "baseline permissive diagnostic PMIF and strict IRQ-v2 replacement",
                       "i2c-mt6375-offline-v1 I2C register table and corrected v2",
                       "historical MTU3/WDT revisions and the frozen v12 evidence"],
        "last_device_state_scope": "no fresh query; last prior test result recorded restored 5.10.245-Corona, slot A, boot completed and original boot SHA match",
        "next_offline_task": "leave v12 frozen; design source-defined readonly PHY inherited-state observations, correlate VBUS/role/TCPC dependencies; no bundled module boot experiments",
        "milestones": [
            {"id": "M0", "goal": "reproducible pinned ARM64 ACK build", "status": "offline_verified"},
            {"id": "M1", "goal": "kernel reaches custom PID1 and retained console log", "status": "device_observed_short_window"},
            {"id": "M2", "goal": "sustained diagnostic boot with observed WDT state and useful log access", "status": "in_progress_v12_unbooted_USB_unattached"},
            {"id": "M3", "goal": "source-checked MT6983 UFS/PHY/power chain and controlled read-only block-device visibility", "status": "not_device_verified"},
            {"id": "M4", "goal": "Android init, real partition mapping and early userspace services", "status": "not_verified"},
            {"id": "M5", "goal": "preserve existing data, validate secure key path, framework/zygote/system_server", "status": "not_verified"},
            {"id": "M6", "goal": "display/input/graphics and interactive desktop", "status": "not_verified"},
            {"id": "M7", "goal": "phone peripherals, power/thermal/suspend and daily stability", "status": "not_verified"}],
        "no_fabricated_eta_or_percentage": True,
    }
    for name in result["navigation"]:
        assert (ROOT / name).is_file(), name
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps({"output": str(args.out), "module_variants_rehashed": len(entries),
                      "unique_module_filenames": 22, "typec_batch_crc_records": 586,
                      "v12_hash_verified": True, "navigation_paths_checked": len(result["navigation"]),
                      "android_config": config_evidence, "hardware_config": hardware_config,
                      "device_contacted": False}, ensure_ascii=False))


if __name__ == "__main__":
    main()
