#include "keyring.h"
int main(void) {
    register uint64_t status __asm__("x0") = TX_QUERY_V1;
    register uint64_t kind __asm__("x1") = TX_KEYRING_V1;
    register uint64_t op __asm__("x3");
    __asm__ volatile("hint #127" : "+r"(status), "+r"(kind), "=r"(op) :: "x2", "memory");
    return !(status == 1 && kind == TX_KEYRING_LIMIT && op == TX_KEYRING_OP);
}
