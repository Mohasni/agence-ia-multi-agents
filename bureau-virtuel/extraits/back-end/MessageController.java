package com.mohasni.bureau.backend.controller;

import com.mohasni.bureau.backend.dto.request.MessageRequest;
import com.mohasni.bureau.backend.dto.response.MessageResponse;
import com.mohasni.bureau.backend.service.MessageService;
import jakarta.validation.Valid;
import lombok.AllArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.UUID;

@RestController
@AllArgsConstructor
@RequestMapping("/api/agents/{agentId}/messages")
public class MessageController {
    private final MessageService messageService;

    @GetMapping
    public List<MessageResponse> getConversation(@PathVariable UUID agentId) {
        return messageService.getConversation(agentId);
    }

    @PostMapping
    @ResponseStatus(HttpStatus.ACCEPTED)
    public MessageResponse envoyer(@PathVariable UUID agentId, @Valid @RequestBody MessageRequest request) {
        return messageService.envoyer(agentId, request);
    }
}
