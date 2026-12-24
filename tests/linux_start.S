/* Linux AArch64 user-space test entry only. Return main's status via exit. */
.text
.global _start
_start:
    bl main
    mov x8, #93
    svc #0
