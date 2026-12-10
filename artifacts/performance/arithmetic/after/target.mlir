module {
  %0 = tinygpu.global_id
  %1 = tinygpu.const -8
  %2 = tinygpu.const 3
  %3 = tinygpu.add %0, %1
  %4 = tinygpu.mul %3, %2
  %5 = tinygpu.sub %4, %0
  %6 = tinygpu.divu %5, %2
  tinygpu.store %0, %6
  tinygpu.ret
}

