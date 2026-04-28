// 5-Stage Pipeline (IF -> ID -> EX -> MEM -> WB)
// Classic RISC pipeline with pipeline registers between each stage

module pipeline_5stage (
    input  wire        clk,
    input  wire        rst_n,
    input  wire [31:0] instr_in,
    input  wire [31:0] data_in,
    output reg  [31:0] result_out,
    output reg         valid_out
);

    // =============================================
    // Stage 1: Instruction Fetch (IF)
    // =============================================
    reg [31:0] if_instr;
    reg        if_valid;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            if_instr  <= 32'd0;
            if_valid  <= 1'b0;
        end else begin
            if_instr  <= instr_in;
            if_valid  <= 1'b1;
        end
    end

    // =============================================
    // Stage 2: Instruction Decode (ID)
    // =============================================
    reg [ 4:0] id_rd;        // destination register
    reg [ 4:0] id_rs1;       // source register 1
    reg [ 4:0] id_rs2;       // source register 2
    reg [31:0] id_imm;       // immediate value
    reg [ 6:0] id_opcode;    // opcode
    reg        id_valid;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            id_rd     <= 5'd0;
            id_rs1    <= 5'd0;
            id_rs2    <= 5'd0;
            id_imm    <= 32'd0;
            id_opcode <= 7'd0;
            id_valid  <= 1'b0;
        end else begin
            // Decode RISC-V-like instruction format
            id_rd     <= if_instr[11:7];
            id_rs1    <= if_instr[19:15];
            id_rs2    <= if_instr[24:20];
            id_imm    <= {{20{if_instr[31]}}, if_instr[31:20]};  // I-type sign-extend
            id_opcode <= if_instr[6:0];
            id_valid  <= if_valid;
        end
    end

    // =============================================
    // Stage 3: Execute (EX)
    // =============================================
    reg [31:0] ex_alu_result;
    reg [ 4:0] ex_rd;
    reg [31:0] ex_rs2_data;
    reg        ex_valid;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ex_alu_result <= 32'd0;
            ex_rd         <= 5'd0;
            ex_rs2_data   <= 32'd0;
            ex_valid      <= 1'b0;
        end else begin
            // ALU: simplified operations based on opcode
            case (id_opcode)
                7'b0010011: ex_alu_result <= id_rs1 + id_imm;  // ADDI
                7'b0110011: ex_alu_result <= id_rs1 + id_rs2;  // ADD
                7'b0000011: ex_alu_result <= id_rs1 + id_imm;  // LOAD address
                7'b0100011: ex_alu_result <= id_rs1 + id_imm;  // STORE address
                7'b1100011: ex_alu_result <= (id_rs1 == id_rs2) ? 32'd1 : 32'd0; // BEQ
                default:    ex_alu_result <= id_imm;
            endcase
            ex_rd         <= id_rd;
            ex_rs2_data   <= id_rs2;
            ex_valid      <= id_valid;
        end
    end

    // =============================================
    // Stage 4: Memory Access (MEM)
    // =============================================
    reg [31:0] mem_data;
    reg [ 4:0] mem_rd;
    reg        mem_valid;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            mem_data  <= 32'd0;
            mem_rd    <= 5'd0;
            mem_valid <= 1'b0;
        end else begin
            case (id_opcode)
                7'b0000011: mem_data <= data_in;               // LOAD: read from memory
                default:    mem_data <= ex_alu_result;          // Others: pass ALU result
            endcase
            mem_rd    <= ex_rd;
            mem_valid <= ex_valid;
        end
    end

    // =============================================
    // Stage 5: Write Back (WB)
    // =============================================
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            result_out <= 32'd0;
            valid_out  <= 1'b0;
        end else begin
            result_out <= mem_data;
            valid_out  <= mem_valid;
        end
    end

endmodule
