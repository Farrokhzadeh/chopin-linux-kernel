#!/usr/bin/env python3
"""Compile the exact patched hold policy against fake charger operations.

Run with patched kernel source as argument. No electrical safety claim is
made by this host-side test; hardware acceptance remains mandatory.
"""
import pathlib
import subprocess
import sys
import tempfile

source = pathlib.Path(sys.argv[1]) / "drivers/power/supply/mediatek/charger_ares/mtk_charger.c"
driver = pathlib.Path(sys.argv[1]) / "drivers/misc/mediatek/pmic/mt6360/pmu/mt6360_pmu_chg.c"
driver_text = driver.read_text()
assert ".is_enabled = mt6360_get_charge_enabled," in driver_text
assert "return mt6360_is_charger_enabled(mpci, en);" in driver_text
body = source.read_text().split("static bool hold_pump_off(", 1)[1].split(
    "static void charger_check_status(", 1)[0]
qc_source = pathlib.Path(sys.argv[1]) / "drivers/power/supply/ti_ares/cp_qc30.c"
qc_body = qc_source.read_text().split("static bool cp_hold_ready(", 1)[1].split(
    "static void cp_workfunc(", 1)[0]
stub = r'''
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include <assert.h>
#include <stdio.h>
typedef uint32_t u32;
#define READ_ONCE(x) (x)
#define pr_info_ratelimited(...) ((void)0)
#define min_t(t,a,b) ((t)(a)<(t)(b)?(t)(a):(t)(b))
#define MAIN_CHARGER 0
#define STANDARD_CHARGER 1
#define META_BOOT 1
#define ADVMETA_BOOT 2
#define POWER_SUPPLY_PROP_COOL_MODE 1
#define POWER_SUPPLY_PROP_PRESENT 2
#define POWER_SUPPLY_PROP_REAL_TYPE 3
#define POWER_SUPPLY_PROP_THERMAL_INPUT_CURRENT 4
#define POWER_SUPPLY_TYPE_USB_HVDCP_3 5
#define POWER_SUPPLY_TYPE_USB_HVDCP_3_PLUS 6
#define POWER_SUPPLY_TYPE_USB_DCP 7
#define POWER_SUPPLY_TYPE_USB_PD 8
#define MTK_PD_CONNECT_PE_READY_SNK 2
#define MTK_PD_CONNECT_PE_READY_SNK_PD30 3
#define MTK_PD_CONNECT_PE_READY_SNK_APDO 4
#define EINVAL 22
#define atomic_read(x) (*(x))
union power_supply_propval { int intval; };
struct charger_device { int dev; bool enabled; };
struct charger_data { int disable_charging_count, thermal_input_current_limit, input_current_limit_by_aicl; };
struct charger_manager {
    struct charger_data chg1_data;
    struct { bool enable_vote; u32 ac_charger_input_current, max_dmivr_charger_current, pd_charger_current; } data;
    struct { bool disable_charger; } sc;
    bool cmd_discharging, is_input_suspend, can_charging, water_detected;
    bool dcp_confirmed, enable_dynamic_mivr, safety_timeout, vbusov_stat, force_disable_pp[1];
    int pd_type, effective_fcc, temp_level, system_temp_level, chr_type, pp_lock[1];
    int *thermal_mitigation_dcp;
    void *main_psy, *usb_psy, *battery_psy;
    struct charger_device *chg1_dev;
};
static bool cool_only_zero_fcc, hold_input_active, hold_input_pd, path, pd, disabled, pump_missing, qc_hold_ready;
static int hold_pd_epoch, contract_mv, contract_ma, contract_error;
struct tcpc_device { int dev; };
static struct tcpc_device port;
static struct tcpc_device *tcpc_dev_get_by_name(const char *name) { return &port; }
static int tcpm_inquire_pd_contract(struct tcpc_device *port, int *mv, int *ma) {
    *mv=contract_mv; *ma=contract_ma; return contract_error;
}
static int vbus, type, icl, writes, last, thermal, read_error, write_error, cool, present, boot, programmed, aicr_read_error, primary_read_error;
static struct charger_device main_dev, pump1, pump2;
enum { CP_STATE_ENTRY, CP_STATE_SW_ENTRY, CP_STATE_DISCONNECT, CP_STATE_STOP_CHARGE, CP_STATE_FLASH2_TUNE };
static struct {
    int usb_present, usb_type, state;
    struct { int vbus_pres, charge_enabled, vbus_volt; } bq2597x;
} pm_state;
static bool charging_allowed;
static bool charger_manager_policy_charging_allowed(void) { return charging_allowed; }
static bool is_disable_charger(void) { return disabled; }
static int get_boot_mode(void) { return boot; }
static bool charger_manager_pd_is_online(void) { return pd; }
static bool mtk_pe_get_is_connect(struct charger_manager *i) { return false; }
static bool mtk_pe20_get_is_connect(struct charger_manager *i) { return false; }
static int battery_get_vbus(void) { return vbus; }
static void mutex_lock(int *p) { ++*p; }
static void mutex_unlock(int *p) { --*p; }
static void put_device(int *p) {}
static struct charger_device *get_charger_by_name(const char *n) {
    return !strcmp(n,"tertiary_chg") ? (pump_missing ? NULL : &pump1) : &pump2;
}
static int charger_dev_is_enabled(struct charger_device *d,bool *e) { if(d==&main_dev && primary_read_error) return -1; *e=d->enabled; return 0; }
static int charger_dev_is_powerpath_enabled(struct charger_device *d,bool *e) { *e=path; return 0; }
static int charger_dev_get_min_input_current(struct charger_device *d,u32 *v) { *v=100000; return 0; }
static int charger_dev_get_input_current(struct charger_device *d,u32 *v) { if (aicr_read_error) return -1; *v=programmed; return 0; }
static int charger_dev_set_input_current(struct charger_device *d,u32 v) {
    ++writes; last=v;
    if (write_error) { --write_error; return -1; }
    programmed=v;
    return 0;
}
static int power_supply_get_property(void *p,int prop,union power_supply_propval *v) {
    if (read_error == prop) return -1;
    switch(prop) {
    case POWER_SUPPLY_PROP_COOL_MODE: v->intval=cool; break;
    case POWER_SUPPLY_PROP_PRESENT: v->intval=present; break;
    case POWER_SUPPLY_PROP_REAL_TYPE: v->intval=type; break;
    default: v->intval=thermal; break;
    }
    return 0;
}
'''
tests = r'''
static struct charger_manager i;
static void reset(void) {
    memset(&i,0,sizeof(i));
    main_dev.enabled=pump1.enabled=pump2.enabled=false;
    cool_only_zero_fcc=path=qc_hold_ready=true;
    hold_input_active=hold_input_pd=pd=disabled=pump_missing=false;
    contract_mv=5000; contract_ma=3000; contract_error=0;
    vbus=5000; type=POWER_SUPPLY_TYPE_USB_HVDCP_3;
    icl=thermal=3000000; writes=last=read_error=write_error=boot=0;
    cool=present=1; programmed=100000; aicr_read_error=primary_read_error=0;
    i.cmd_discharging=true; i.data.enable_vote=true;
    i.data.ac_charger_input_current=i.data.pd_charger_current=3000000; i.chr_type=STANDARD_CHARGER;
    i.chg1_data.disable_charging_count=1;
    i.chg1_data.thermal_input_current_limit=i.chg1_data.input_current_limit_by_aicl=-1;
    i.thermal_mitigation_dcp=&icl;
    i.main_psy=i.usb_psy=i.battery_psy=&i; i.chg1_dev=&main_dev;
}
#define FIXED_PD pd=true;type=POWER_SUPPLY_TYPE_USB_PD;i.pd_type=MTK_PD_CONNECT_PE_READY_SNK_PD30
#define BLOCK(expr) do { reset(); expr; charger_update_hold_input(&i,true); assert(writes==0); } while(0)
#define CAP(expr,expected) do { reset(); expr; charger_update_hold_input(&i,true); assert(writes==1 && last==expected); } while(0)
int main(void) {
    reset(); charger_update_hold_input(&i,true);
    assert(writes==1 && last==500000 && hold_input_active && i.pp_lock[0]==0);
    i.is_input_suspend=true; charger_update_hold_input(&i,true);
    assert(writes==2 && last==100000 && !hold_input_active);
    CAP(i.chg1_data.input_current_limit_by_aicl=200000,200000);
    CAP(i.chg1_data.thermal_input_current_limit=300000,300000);
    CAP(thermal=250000,250000);
    CAP(icl=400000,400000);
    CAP(i.data.ac_charger_input_current=350000,350000);
    CAP(type=POWER_SUPPLY_TYPE_USB_DCP;i.dcp_confirmed=true,500000);
    CAP(i.enable_dynamic_mivr=true;i.data.max_dmivr_charger_current=150000,150000);
    BLOCK(i.is_input_suspend=true);
    BLOCK(i.cmd_discharging=false);
    BLOCK(i.can_charging=true);
    BLOCK(i.effective_fcc=1);
    BLOCK(cool_only_zero_fcc=false);
    BLOCK(i.chg1_data.disable_charging_count=2);
    BLOCK(i.water_detected=true);
    BLOCK(i.temp_level=1);
    BLOCK(i.system_temp_level=1);
    BLOCK(i.safety_timeout=true);
    BLOCK(i.vbusov_stat=true);
    BLOCK(i.sc.disable_charger=true);
    BLOCK(pd=true);
    CAP(FIXED_PD,1500000);
    CAP(FIXED_PD;contract_ma=1000,1000000);
    CAP(FIXED_PD;i.data.pd_charger_current=1200000,1200000);
    CAP(FIXED_PD;thermal=900000,900000);
    CAP(FIXED_PD;i.chg1_data.input_current_limit_by_aicl=800000,800000);
    CAP(FIXED_PD;i.chg1_data.thermal_input_current_limit=700000,700000);
    CAP(FIXED_PD;i.enable_dynamic_mivr=true;i.data.max_dmivr_charger_current=1200000,1200000);
    BLOCK(FIXED_PD;contract_error=-1);
    BLOCK(FIXED_PD;contract_mv=9000);
    BLOCK(FIXED_PD;contract_ma=0);
    BLOCK(FIXED_PD;i.pd_type=MTK_PD_CONNECT_PE_READY_SNK_APDO);
    BLOCK(FIXED_PD;i.is_input_suspend=true);
    BLOCK(FIXED_PD;pump1.enabled=true);
    BLOCK(FIXED_PD;i.safety_timeout=true);
    BLOCK(FIXED_PD;thermal=0);
    reset(); FIXED_PD; charger_update_hold_input(&i,true);
    assert(writes==1 && last==1500000 && hold_input_pd);
    programmed=100000; charger_update_hold_input(&i,true); assert(writes==1);
    ++hold_pd_epoch; charger_update_hold_input(&i,true);
    assert(writes==2 && last==100000 && !hold_input_active);
    charger_update_hold_input(&i,true); assert(writes==3 && last==1500000);
    contract_ma=900; charger_update_hold_input(&i,true); assert(last==900000);
    contract_error=-1; charger_update_hold_input(&i,true);
    assert(last==100000 && !hold_input_active);
    BLOCK(qc_hold_ready=false);
    CAP(qc_hold_ready=false;type=POWER_SUPPLY_TYPE_USB_DCP;i.dcp_confirmed=true,500000);
    BLOCK(disabled=true);
    BLOCK(pump1.enabled=true);
    BLOCK(pump2.enabled=true);
    BLOCK(main_dev.enabled=true);
    BLOCK(primary_read_error=1);
    BLOCK(aicr_read_error=1);
    BLOCK(pump_missing=true);
    BLOCK(path=false);
    BLOCK(i.force_disable_pp[0]=true);
    BLOCK(vbus=9000);
    BLOCK(vbus=4600);
    BLOCK(type=POWER_SUPPLY_TYPE_USB_DCP);
    BLOCK(type=99);
    BLOCK(boot=META_BOOT);
    BLOCK(cool=0);
    BLOCK(present=0);
    BLOCK(thermal=0);
    BLOCK(read_error=POWER_SUPPLY_PROP_THERMAL_INPUT_CURRENT);
    BLOCK(i.chg1_data.input_current_limit_by_aicl=0);
    reset(); charger_update_hold_input(&i,false); assert(writes==0);
    reset(); write_error=1; charger_update_hold_input(&i,true);
    assert(writes==2 && last==100000 && !hold_input_active);
    reset(); charger_update_hold_input(&i,true);
    charger_update_hold_input(&i,false); assert(last==100000 && !hold_input_active);
    reset(); charger_update_hold_input(&i,true);
    charger_update_hold_input(&i,true); assert(writes==1);
    programmed=200000; charger_update_hold_input(&i,true); assert(writes==1);
    thermal=150000; charger_update_hold_input(&i,true); assert(writes==2 && last==150000);
    qc_hold_ready=false; charger_update_hold_input(&i,true); assert(last==100000 && !hold_input_active);
    pm_state.usb_present=1; pm_state.usb_type=POWER_SUPPLY_TYPE_USB_HVDCP_3;
    pm_state.bq2597x.vbus_pres=1; pm_state.bq2597x.vbus_volt=5000;
    pm_state.state=CP_STATE_ENTRY; assert(cp_hold_ready(true,0,0));
    pm_state.state=CP_STATE_SW_ENTRY; assert(cp_hold_ready(true,0,0));
    pm_state.state=CP_STATE_STOP_CHARGE; assert(!cp_hold_ready(true,0,0));
    pm_state.state=CP_STATE_DISCONNECT; assert(!cp_hold_ready(true,0,0));
    pm_state.state=CP_STATE_FLASH2_TUNE; assert(!cp_hold_ready(true,0,0));
    pm_state.state=CP_STATE_ENTRY;
    assert(!cp_hold_ready(false,0,0));
    assert(!cp_hold_ready(true,-1,0)); assert(!cp_hold_ready(true,0,-1));
    pm_state.bq2597x.charge_enabled=1; assert(!cp_hold_ready(true,0,0));
    pm_state.bq2597x.charge_enabled=0; pm_state.bq2597x.vbus_volt=9000;
    assert(!cp_hold_ready(true,0,0)); pm_state.bq2597x.vbus_volt=5000;
    charging_allowed=true; assert(!cp_hold_ready(true,0,0)); charging_allowed=false;
    pm_state.usb_present=0; assert(!cp_hold_ready(true,0,0));
    puts("hold policy, fixed PD and QC readiness checks passed");
}
'''
with tempfile.TemporaryDirectory() as td:
    c = pathlib.Path(td) / "hold.c"
    exe = pathlib.Path(td) / "hold"
    c.write_text(stub + "\nstatic bool hold_pump_off(" + body + "\nstatic bool cp_hold_ready(" + qc_body + tests)
    subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Wno-unused-parameter",
                    "-Werror", str(c), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)

# Keep the PDC regression in the existing CI test entrypoint.
subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name("check-pdc-cache.py")), sys.argv[1]], check=True)
