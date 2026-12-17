import ast, struct, tempfile, zipfile, time
from pathlib import Path
src=Path('dm/gfx/tools/shader_split.py').read_text()
tree=ast.parse(src)
names={'lenctl_shader','check','sph_stage','glslc_stage','nvn2_ctl','ctl_len','zip_jobs'}
for node in tree.body:
    if isinstance(node,ast.FunctionDef) and node.name in names or isinstance(node,ast.Assign) and ast.unparse(node.targets[0]).startswith(('PKFF','VZIP','ZIP','(CTL_MAGIC','NVN2_KEY_CTL','SPH_STAGE')):
        exec(compile(ast.Module([node],[]),'split','exec'))
with tempfile.TemporaryDirectory() as td:
    p=Path(td)/'x.zip'
    p.write_bytes(PKFF+bytes(16))
    with zipfile.ZipFile(p,'a') as z:
        for word,stage in [(0x461,'vs'),(0x1461,'ps'),(0,'cs')]:
            b=bytearray(8+2001+1024)
            struct.pack_into('<II4s',b,0,2001,0,CTL_MAGIC)
            struct.pack_into('<I',b,40,2001)
            struct.pack_into('<I',b,8+0x704,1024)
            b[2009:2013]=GFX_MAGIC if word else CS_MAGIC
            struct.pack_into('<I',b,2009+48,word)
            z.writestr(stage,b)
    jobs,seen=zip_jobs([(p,'x.zip')])
    assert seen=={p} and len(jobs)==3
    with zipfile.ZipFile(p) as z:
        for stage in z.namelist():
            b=z.read(stage)
            assert lenctl_shader(b,stage)[0][1]==stage
            assert not lenctl_shader(b[:-1],stage)
            assert not lenctl_shader(b+b'x',stage)
print('Shader tests passed')

import subprocess
svc=Path("dm/host/hle_svc.c").read_text()
nvn=Path("dm/gfx/nvn/hle_nvn.c").read_text()
host_test=r"""#include <stdint.h>
#include <stddef.h>
#include <assert.h>
#include <stdatomic.h>
#include <stdlib.h>
static uint8_t *g_as, *g_stack;
static size_t g_reserve,g_stack_cap;
typedef int cmd_t;
HOST_CODE
NVN_CODE
int main(void) {
    uint64_t span=1ULL<<36, a=0x8000000, b=span;
    g_as=(void*)(3*span-4096); g_reserve=8192;
    g_stack=(void*)(3*span); g_stack_cap=4096;
    assert(pn_legacy_buffer(8,1)==8);
    pn_legacy_region(&a,&b);
    assert(a==3*span-4096 && b==3*span+4096);
    assert(pn_legacy_buffer(8,1)==3*span+8);
    assert(pn_legacy_buffer(span-8,8)==3*span-8);
    assert(pn_legacy_buffer(4095,2)==4095);
    assert(!pn_legacy_buffer(0,1));
    assert(pn_legacy_buffer(span+8,1)==span+8);
    a=0x8000000; b=1ULL<<31; pn_legacy_region(&a,&b);
    assert(a==3*span && b==a+4096);
    cmd_t first=1, second=2;
    pn_callback_scope x={&first,NULL}, y={&second,&x};
    pn_callbacks=&x; assert(pn_inside_callback(&first)&&!pn_inside_callback(&second));
    pn_callbacks=&y; assert(pn_inside_callback(&first)&&pn_inside_callback(&second));
    pn_callbacks=NULL; assert(!pn_inside_callback(&first));
}
"""
host_test=host_test.replace("HOST_CODE",svc[svc.index("static _Atomic int legacy_layout;"):svc.index("// The address lies in the guest address block")])
host_test=host_test.replace("NVN_CODE",nvn[nvn.index("typedef struct pn_callback_scope"):nvn.index("static uint8_t *cmd_alloc_keep(cmd_t *o, uint32_t size, uint32_t keep) {")])
with tempfile.TemporaryDirectory() as td:
    binary=Path(td)/'legacy'
    subprocess.run(['cc','-std=c11','-Wall','-Werror','-x','c','-','-o',binary],input=host_test,text=True,check=True)
    subprocess.run([binary],check=True)
print('Legacy region and nested callback checks passed')
