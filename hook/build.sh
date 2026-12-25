#!/bin/bash
# Build our N6PWAV.DLL -> ../build/N6PWAV.DLL. Inputs in ../build: font.h (tools/fontgen.py), patches.h
# (tools/patchgen.py; empty if missing), dict.h (tools/names.py). Needs clang, lld-link, llvm-dlltool.
set -e
cd "$(dirname "$0")"; B=../build; mkdir -p $B
[ -f $B/patches.h ] || printf 'static u8 BLOB[1];\n#define NPATCHES 0u\nstatic const struct patch PATCHES[1];\n' > $B/patches.h
printf 'LIBRARY KERNEL32.dll\nEXPORTS\nGetModuleFileNameA@12\nCreateFileA@28\nWriteFile@20\nGetFileAttributesA@4\nVirtualProtect@16\nFlushInstructionCache@12\nGetCurrentProcess@0\nReadFile@20\nGetFileSize@8\nCloseHandle@4\nCreateDirectoryA@8\nMoveFileExA@12\nDeleteFileA@4\nVirtualAlloc@16\nVirtualFree@12\nSetFilePointer@16\nLoadLibraryA@4\nGetProcAddress@8\n' > $B/kernel32.def
llvm-dlltool -m i386 -k -d $B/kernel32.def -l $B/kernel32.lib
CC="clang --target=i686-pc-windows-msvc $HOOK_CFLAGS -O2 -ffreestanding -fno-builtin -nostdlib -Wall -I$B"
OBJ=""
for f in main log exepatch datafiles text names wrap; do $CC -c $f.c -o $B/$f.o; OBJ="$OBJ $B/$f.o"; done
lld-link /dll /nodefaultlib /entry:DllMain /machine:x86 /out:$B/N6PWAV.DLL $OBJ $B/kernel32.lib
echo built build/N6PWAV.DLL
