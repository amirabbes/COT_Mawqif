package tn.supcom.cot.api.controllers.managers;

import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.persistence.EntityNotFoundException;
import jakarta.ws.rs.BadRequestException;
import jakarta.ws.rs.ClientErrorException;
import tn.supcom.cot.api.controllers.repositories.BlacklistRepository;
import tn.supcom.cot.api.entities.BlacklistEntry;

import java.util.Comparator;
import java.util.List;

/** Liste noire des plaques, gérée par l'exploitant. Une plaque listée est refusée à l'entrée (alerte unauthorized_access). */
@ApplicationScoped
public class BlacklistManager {

    @Inject
    private BlacklistRepository repository;

    public List<BlacklistEntry> list() {
        return repository.findAll().stream().sorted(Comparator.comparing(BlacklistEntry::getPlate)).toList();
    }

    public synchronized BlacklistEntry add(String plateInput, String reasonInput, String addedBy) {
        var plate = ReservationManager.normalizePlate(plateInput);
        var reason = reasonInput == null ? "" : reasonInput.trim();
        if (reason.length() < 3 || reason.length() > 200) {
            throw new BadRequestException("Le champ 'reason' est obligatoire (3 à 200 caractères).");
        }
        if (repository.findById(plate).isPresent()) {
            throw new ClientErrorException("Plaque déjà sur la liste noire : " + plate, 409);
        }
        return repository.save(BlacklistEntry.of(plate, reason, addedBy));
    }

    public synchronized void remove(String plateInput) {
        var plate = ReservationManager.normalizePlate(plateInput);
        if (!repository.delete(plate)) {
            throw new EntityNotFoundException("Plaque absente de la liste noire : " + plate);
        }
    }
}
