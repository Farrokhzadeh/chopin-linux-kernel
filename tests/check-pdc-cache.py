#!/usr/bin/env python3
"""Compile vendor PDC cache/setup helpers against fake hardware."""
import pathlib
import subprocess
import sys
import tempfile

source = (pathlib.Path(sys.argv[1]) / "drivers/power/supply/mediatek/charger_ares/mtk_pdc.c").read_text()
cache = source.split("static struct pdc *pd = NULL;", 1)[1].split("void pdc_get_reset_idx", 1)[0]
setup = source.split("int pdc_setup(int idx)", 1)[1].split("void pdc_get_cap_max_watt", 1)[0]
stub = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#define ADAPTER_CAP_MAX_NR 10
#define ADAPTER_OK 0
#define EINVAL 22
#define PD_VBUS_IR_DROP_THRESHOLD 1200
#define chr_err(...) ((void)0)
typedef int atomic_t;
#define ATOMIC_INIT(v) (v)
#define atomic_set(p,v) (*(p)=(v))
static int atomic_xchg(atomic_t *p, int v) { int old=*p; *p=v; return old; }
struct pd_cap { int nr,selected_cap_idx,max_mv[10],ma[10]; };
struct pdc { struct pd_cap cap; int pd_idx,pd_reset_idx,pd_cap_max_watt,pd_boost_idx,pd_buck_idx,pdc_input_current_limit_setting; struct {int min_charger_voltage;} data; };
static struct pdc state, *pd=&state;
static int adapter_ret, requests, writes, limit=100000, mivr=4400000, profiles=1, advertised_ma=3000;
static bool allowed, ready=true;
static bool adapter_is_support_pd(void) { return ready; }
static void adapter_get_cap(struct pd_cap *cap) { cap->nr=profiles; cap->selected_cap_idx=0; cap->max_mv[0]=5000; cap->ma[0]=advertised_ma; }
static int charger_get_mivr(unsigned int *v) {*v=mivr;return 0;}
static int charger_get_input_current(unsigned int *v) {*v=limit;return 0;}
static int charger_set_input_current(unsigned int v) {limit=v;++writes;return 0;}
static int adapter_set_cap(int mv,int ma) {++requests;return adapter_ret;}
static bool charger_manager_policy_charging_allowed(void) { return allowed; }
static void enable_vbus_ovp(bool v) {}
static int pdc_set_mivr(int v) {mivr=v;return 0;}
static void pdc_get_idx(int idx,int *boost,int *buck) {*boost=*buck=idx;}
'''
tests = r'''
int main(void) {
    state.data.min_charger_voltage=4400000;
    pdc_invalidate_connection(); pdc_init_table();
    assert(state.pd_idx==-1 && state.pd_reset_idx==-1 && state.pd_cap_max_watt==-1);
    assert(pdc_setup(0)==0 && requests==1 && writes==0 && state.pd_idx==0);
    assert(pdc_setup(0)==-100 && requests==1);
    pdc_invalidate_connection(); pdc_init_table();
    assert(pdc_setup(0)==0 && requests==2 && writes==0);
    pdc_invalidate_connection(); pdc_init_table();
    adapter_ret=3;
    assert(pdc_setup(0)==3 && requests==3 && state.pd_idx==-1);
    adapter_ret=0;
    assert(pdc_setup(0)==0 && requests==4 && state.pd_idx==0);
    assert(pdc_setup(-1)==-EINVAL && pdc_setup(1)==-EINVAL && requests==4);
    pdc_invalidate_connection(); pdc_init_table(); allowed=true;
    assert(pdc_setup(0)==0 && writes==1 && limit==3000000);
    pdc_invalidate_connection(); advertised_ma=1000; pdc_init_table(); allowed=false; adapter_ret=3;
    assert(pdc_setup(0)==3 && limit==1000000 && writes==2 && state.pd_idx==-1);
    pdc_invalidate_connection(); profiles=0; pdc_init_table();
    assert(pdc_setup(0)==-EINVAL && state.pd_idx==-1);
    puts("PDC cache, request retry and hold current ownership checks passed");
}
'''
with tempfile.TemporaryDirectory() as td:
    c = pathlib.Path(td) / "pdc.c"
    exe = pathlib.Path(td) / "pdc"
    c.write_text(stub + cache + "\nint pdc_setup(int idx)" + setup + tests)
    subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Wno-unused-parameter", "-Wno-sign-compare", "-Werror",
                    str(c), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
