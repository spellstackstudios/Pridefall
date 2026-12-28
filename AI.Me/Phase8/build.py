"""Generate a CPU-only native CLI project from the local ZONOS3 checkout."""
from pathlib import Path
import shutil
root=Path(__file__).resolve().parent
source=root.parents[1]/'Code/Zyphra/ZONOS3-Mini/servers/ggml'
out=root/'native'
out.mkdir(exist_ok=True)
for directory in ('src','vendor'):
    shutil.copytree(source/directory,out/directory,dirs_exist_ok=True)
project=(source/'CMakeLists.txt').read_text(encoding='utf8')
body=project[project.index('set(GGML_BUILD_TESTS'):project.index('add_executable(zac-cli')]
body=body.replace('add_subdirectory(ggml)','add_subdirectory("'+source.as_posix()+'/ggml" ggml)')
body=body.replace('ggml/include',source.as_posix()+'/ggml/include')
body=body.replace('$'+'{CMAKE_CURRENT_SOURCE_DIR}/../../model', (source.parents[1]/'model').as_posix())
(out/'CMakeLists.txt').write_text("""cmake_minimum_required(VERSION 3.18)
project(pridefall_voice C CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_C_STANDARD 11)
set(BUILD_SHARED_LIBS OFF)
add_compile_options(/utf-8 /bigobj)
add_compile_definitions(NOMINMAX _CRT_SECURE_NO_WARNINGS)
"""+body,encoding='utf8')
p=out/'src/main.cpp'
s=p.read_text(encoding='utf8')
s=s[:s.index('static int request_prompt_main')]+s[s.index('int main(int argc'):]
s='\n'.join(line for line in s.splitlines() if not line.startswith('#include "server/'))
s=s.replace('return request_prompt_main(argc, argv);','return 2;')
s=s.replace('int main(int argc, char ** argv) {','''#include <iostream>
int main(int argc, char ** argv) {
    std::string spoken;
    if (argc>4 && !strcmp(argv[2],"--tts") && !strcmp(argv[3],"@stdin")) {
        std::getline(std::cin,spoken);
        if (spoken.empty()) return 2;
        argv[3]=spoken.data();
    }''')
from resident_build import patch
p.write_text(patch(s),encoding='utf8')
# CPU build uses the standard im2col path, not the Metal-only patched kernel.
p=out/'src/zac.cpp'
s=p.read_text(encoding='utf8')
i=s.index('        if (rc.m.use_conv1d) {')
j=s.index('        auto * padded =',i)
p.write_text(s[:i]+s[j:],encoding='utf8')

p=out/'src/zac-encoder.cpp'
s=p.read_text(encoding='utf8')
s=s.replace('m.is_gpu && ggml_backend_supports_op(m.backend, ggml_conv_1d_implicit(pc, w, x, 7, 1, 1, 6))','false')
p.write_text(s,encoding='utf8')

